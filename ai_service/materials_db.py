"""
Materials database module — engineering materials library + element data + mixer.

Sources (all free):
  - Curated engineering library (~90 entries, MatWeb-style typical values;
    MIL-HDBK-5 / ASM conventions for alloys) extending the 48-entry KB in
    data/knowledge/materials.json
  - mendeleev 1.4 (MIT) — periodic-table property sheet for ~90 elements
    (density, melting/boiling points, thermal conductivity, heat capacity,
    radii, crustal abundance)
  - Rule-of-mixtures blending for the alloy/composite mixer (density via
    specific volumes, E via Voigt/Reuss bounds, Wiener bounds for k/σ,
    linear CTE/cp, weakest-link tmax)

Endpoints (proxied under /api/matdb/):
  GET  /api/matdb/materials        — full library (client-side search/filter)
  GET  /api/matdb/elements         — mendeleev property sheet
  POST /api/matdb/mix              — {components:[{id,weight_pct}]} → blend
  GET  /api/matdb/status
"""

from __future__ import annotations

import logging
import math
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)

router = APIRouter()

# ---------------------------------------------------------------------------
# Curated engineering materials library
# fields: id, name, family, class, density kg/m³, E GPa, nu, yield MPa,
#         uts MPa, elong %, hardness, fatigue MPa, cte 1e-6/K, k W/mK,
#         cp J/kgK, ec MS/m, tmax °C, cost $/kg, notes, applications
# ---------------------------------------------------------------------------

_KEYS = ("id", "name", "family", "cls", "rho", "E", "nu", "yield", "uts",
         "elong", "hardness", "fatigue", "cte", "k", "cp", "ec", "tmax",
         "cost", "notes", "apps")

_RAW: List[tuple] = [
    # ---- carbon & alloy steels -------------------------------------------
    ("steel-1018", "AISI 1018 Cold-Drawn", "Steel", "metal", 7870, 200, 0.29, 370, 440, 15, "130 HB", 230, 12.5, 51, 486, 6.1, 550, 1.2, "General-purpose CD shafting; good weldability", "shafts, pins, gears, fittings"),
    ("steel-1020", "AISI 1020 Normalized", "Steel", "metal", 7850, 200, 0.29, 250, 400, 25, "110 HB", 200, 12.5, 50, 486, 5.8, 550, 1.1, "Cheap, weldable structural/case-hardening grade", "weldments, case-hardened parts"),
    ("steel-1045", "AISI 1045 Q&T (550-600°C)", "Steel", "metal", 7830, 205, 0.29, 530, 670, 16, "240 HB", 340, 13.0, 45, 486, 5.8, 550, 1.5, "Workhorse QT shaft steel; induction-hardenable surface", "shafts, gears, keys, studs"),
    ("steel-1080", "AISI 1080 Q&T (spring)", "Steel", "metal", 7810, 205, 0.29, 750, 950, 10, "280 HB", 480, 12.5, 43, 480, 5.5, 500, 1.6, "Springs, blades, wear parts", "springs, knives, leaves"),
    ("steel-4130", "AISI 4130 Normalized", "Steel", "metal", 7800, 205, 0.30, 460, 590, 20, "170 HB", 300, 12.5, 44, 480, 5.4, 550, 2.8, "Chromoly — weldable airframe/moto tubing", "tubing, frames, roll cages"),
    ("steel-4140", "AISI 4140 Q&T (550-600°C)", "Steel", "metal", 7850, 205, 0.29, 655, 800, 16, "235 HB", 400, 12.4, 42, 475, 5.2, 550, 2.5, "Cr-Mo QT steel; high toughness + hardness", "gears, axles, molds, tools"),
    ("steel-4340", "AISI 4340 Q&T", "Steel", "metal", 7850, 205, 0.29, 900, 1050, 12, "300 HB", 520, 12.4, 42, 475, 5.0, 550, 3.2, "Ni-Cr-Mo — highest hardenability common steel", "crankshafts, landing gear, barrels"),
    ("steel-8620", "AISI 8620 Carburized (core)", "Steel", "metal", 7850, 205, 0.29, 410, 610, 22, "170 HB", 320, 12.0, 43, 480, 5.4, 550, 2.4, "Case ~60 HRC over tough core; gear steel", "gears, pins, bushings"),
    ("steel-52100", "AISI 52100 Bearing (61-65 HRC)", "Steel", "metal", 7810, 205, 0.30, 1200, 1350, 8, "61-65 HRC", None, 12.5, 40, 480, 5.0, 200, 3.0, "Through-hardened bearing steel; contact-fatigue rated by L10", "bearings, races, dies"),
    ("steel-a36", "A36 Structural", "Steel", "metal", 7850, 200, 0.26, 250, 440, 20, "—", 210, 12.0, 52, 486, 5.8, 400, 0.9, "Universal structural carbon steel", "beams, plates, brackets"),
    ("steel-d2", "D2 Tool Steel (58-60 HRC)", "Steel", "metal", 7700, 210, 0.27, 1300, 1300, 5, "58-60 HRC", None, 7.6, 20, 460, 2.6, 400, 8.0, "High-Cr cold-work; excellent wear + dimensional stability", "blanking, trimming, coining dies"),
    ("steel-h13", "H13 Hot-Work Tool (44-48 HRC)", "Steel", "metal", 7750, 210, 0.28, 1500, 1500, 10, "44-48 HRC", None, 11.5, 29, 460, 3.5, 600, 9.0, "Cr-Mo-V; thermal fatigue resistant", "die casting, forge, extrusion dies"),
    ("steel-o1", "O1 Oil-Hardening (58-62 HRC)", "Steel", "metal", 7800, 205, 0.28, 1400, 1400, 5, "58-62 HRC", None, 9.0, 24, 470, 3.0, 300, 6.0, "Air-hardening variant of water-hardening; dimensionally stable HT", "knives, punches, gauges"),
    ("steel-m2", "M2 HSS (63-66 HRC)", "Steel", "metal", 8000, 230, 0.28, 2700, 2700, None, "63-66 HRC", None, 7.0, 24, 420, 2.2, 600, 25.0, "Moly HSS; red-hard to ~600°C", "drills, taps, mills, broaches"),
    # ---- stainless steels --------------------------------------------------
    ("ss-304", "304 Stainless (annealed)", "Stainless", "metal", 8000, 193, 0.30, 215, 585, 45, "150 HB", 275, 17.3, 16, 500, 1.45, 800, 3.5, "18/8 general purpose; sensitization risk 425-815°C", "food, chemical, architectural"),
    ("ss-316", "316 Stainless (annealed)", "Stainless", "metal", 8000, 193, 0.30, 240, 565, 40, "150 HB", 270, 16.0, 16, 500, 1.45, 800, 5.0, "304 + 2-3% Mo — pitting resistance (PREN ~25)", "marine, pharma, chemical"),
    ("ss-316l", "316L Stainless (low C)", "Stainless", "metal", 8000, 193, 0.30, 170, 485, 40, "140 HB", 240, 16.0, 16, 500, 1.45, 800, 5.0, "Low-carbon — no weld-sensitization", "welded chemical equipment"),
    ("ss-430", "430 Stainless (ferritic)", "Stainless", "metal", 7700, 200, 0.28, 205, 450, 22, "160 HB", 230, 10.4, 26, 460, 1.6, 750, 2.2, "Magnetic, decorative; no Mo", "trim, appliances, automotive"),
    ("ss-410", "410 Stainless Q&T", "Stainless", "metal", 7750, 200, 0.30, 410, 620, 18, "250 HB", 320, 9.9, 25, 470, 1.7, 600, 3.5, "Martensitic — hardenable; moderate corrosion", "valves, shafts, fasteners"),
    ("ss-174", "17-4 PH H900", "Stainless", "metal", 7800, 197, 0.30, 1100, 1310, 8, "375 HB", 570, 10.8, 18, 435, 2.3, 315, 12.0, "Precipitation-hardened; high strength + corrosion", "aero parts, shafts, valves"),
    ("ss-2205", "2205 Duplex", "Stainless", "metal", 7800, 200, 0.30, 450, 640, 25, "290 HB", 310, 13.0, 19, 475, 1.3, 300, 8.0, "Duplex — 2× strength of 316, SCC resistant", "pressure vessels, marine risers"),
    ("ss-303", "303 Free-Machining", "Stainless", "metal", 8000, 190, 0.30, 240, 520, 30, "160 HB", 260, 17.3, 19, 500, 1.45, 800, 4.0, "S-added — ~1.5× machinability of 304", "turned fittings, screws"),
    ("ss-440c", "440C Stainless (58-60 HRC)", "Stainless", "metal", 7800, 210, 0.28, 1700, 1700, 5, "58-60 HRC", None, 9.5, 20, 450, 1.6, 300, 15.0, "Corrosion-resistant bearing/knife steel", "bearings, premium knives"),
    # ---- cast irons ---------------------------------------------------------
    ("ci-gray", "Gray Cast Iron (Class 30)", "Cast iron", "metal", 7150, 110, 0.28, None, 210, 0.5, "180-250 HB", None, 10.0, 48, 500, 1.2, 450, 1.0, "Graphite flakes: damping + machinability; compressive ~700 MPa", "engine blocks, machine bases, brake discs"),
    ("ci-ductile", "Ductile Iron 60-40-18", "Cast iron", "metal", 7100, 166, 0.28, 276, 414, 18, "250 HB", 190, 10.4, 22, 500, 1.5, 450, 1.3, "Spheroidal graphite — steel-like toughness", "cranks, pipes, gearing"),
    ("ci-cgi", "Compacted Graphite Iron", "Cast iron", "metal", 7150, 140, 0.28, 220, 350, 1.0, "240 HB", 160, 10.5, 30, 500, 1.4, 450, 1.6, "Between gray & ductile; high damping + stiffness", "diesel blocks, brake discs"),
    # ---- aluminum ------------------------------------------------------------
    ("al-1100", "Aluminum 1100-H14", "Aluminum", "metal", 2710, 69, 0.33, 115, 130, 5, "30 HB", 55, 16.7, 222, 896, 33, 200, 3.8, "99% Al — formable, conductive, corrosion-proof", "sheet metal, heat sinks, chemical"),
    ("al-3003", "Aluminum 3003-H14", "Aluminum", "metal", 2730, 69, 0.33, 145, 160, 6, "38 HB", 65, 17.0, 193, 900, 21, 200, 4.0, "Mn-alloyed general purpose; good formability", "ducting, tanks, roofing"),
    ("al-5052", "Aluminum 5052-H32", "Aluminum", "metal", 2680, 70, 0.33, 195, 228, 12, "45 HB", 95, 13.8, 138, 900, 15, 200, 4.6, "Medium strength, excellent fatigue + formability", "fuel lines, enclosures, marine"),
    ("al-5083", "Aluminum 5083-H111", "Aluminum", "metal", 2660, 70, 0.34, 215, 305, 12, "65 HB", 110, 14.5, 117, 900, 8, 200, 6.0, "Marine grade — seawater + weldable", "ships, pressure vessels, cryo"),
    ("al-6061", "Aluminum 6061-T6", "Aluminum", "metal", 2700, 69, 0.33, 276, 310, 14, "95 HB", 96, 23.5, 167, 896, 25, 150, 4.5, "Structural workhorse; weldable, good machinability", "frames, fixtures, brackets"),
    ("al-6063", "Aluminum 6063-T5", "Aluminum", "metal", 2700, 69, 0.33, 145, 185, 8, "60 HB", 70, 23.4, 201, 900, 28, 150, 4.0, "Architectural extrusion alloy; excellent surface", "frames, profiles, heat sinks"),
    ("al-7075", "Aluminum 7075-T6", "Aluminum", "metal", 2810, 72, 0.33, 503, 572, 11, "150 HB", 160, 23.0, 130, 896, 7, 120, 8.5, "Highest-strength Al; poor weldability, use T73 for SCC", "aero structures, racing, dies"),
    ("al-2024", "Aluminum 2024-T3", "Aluminum", "metal", 2780, 73, 0.33, 345, 483, 18, "120 HB", 140, 23.0, 121, 896, 17, 120, 6.5, "Damage-tolerant aero sheet; fatigue resistant", "aircraft skin, fuselage"),
    ("al-a356", "A356-T6 Cast", "Aluminum", "metal", 2680, 73, 0.33, 220, 290, 6, "80 HB", 100, 21.0, 150, 900, 15, 150, 5.5, "Al-Si-Mg casting; good ductility for a casting", "wheels, housings, marine"),
    ("al-a380", "A380 Die Cast", "Aluminum", "metal", 2710, 75, 0.33, 160, 320, 3.5, "85 HB", 110, 20.0, 96, 900, 12, 150, 5.0, "High-pressure die casting alloy; excellent fluidity", "housings, covers, brackets"),
    # ---- copper & brass & bronze -------------------------------------------
    ("cu-c110", "Copper C110 (ETP, annealed)", "Copper", "metal", 8940, 120, 0.34, 70, 220, 45, "40 HB", 75, 16.7, 386, 385, 58, 250, 9.5, "101% IACS — the conductivity reference", "busbars, windings, plumbing"),
    ("cu-c172", "Beryllium Copper C172 (aged)", "Copper", "metal", 8250, 128, 0.31, 1100, 1300, 3, "400 HB", 450, 17.0, 110, 435, 10, 200, 45.0, "Precipitation hardened; non-sparking, non-magnetic", "springs, connectors, tools"),
    ("cu-c260", "Cartridge Brass C260 (annealed)", "Copper", "metal", 8530, 105, 0.34, 100, 320, 40, "60 HB", 100, 20.6, 120, 380, 15, 200, 6.5, "70/30 — deep-drawable, ductile", "cartridge cases, hardware"),
    ("cu-c360", "Free-Cutting Brass C360", "Copper", "metal", 8500, 105, 0.34, 255, 380, 12, "80 HB", 140, 20.0, 115, 380, 15, 200, 7.0, "Best general machinability (~80%)", "fittings, screws, valves"),
    ("cu-c510", "Phosphor Bronze C510", "Copper", "metal", 8800, 105, 0.34, 240, 340, 25, "70 HB", 130, 18.0, 64, 385, 9, 200, 12.0, "Fatigue + corrosion resistant spring metal", "springs, connectors, diaphragms"),
    ("cu-c932", "Bearing Bronze C932", "Copper", "metal", 8800, 100, 0.34, 145, 220, 12, "60 HB", 90, 18.0, 42, 380, 7, 150, 11.0, "Sintered self-lubricating bearing; PV-limited", "bushings, plain bearings"),
    ("cu-cuni", "Cupronickel 70/30", "Copper", "metal", 8940, 162, 0.33, 240, 400, 25, "80 HB", 130, 17.0, 29, 380, 4, 300, 15.0, "Seawater resistant; biofouling resistant", "condensers, desalination, marine"),
    # ---- nickel alloys -------------------------------------------------------
    ("ni-monel400", "Monel 400 (annealed)", "Nickel", "metal", 8830, 175, 0.28, 345, 550, 35, "90 HRB", 220, 14.2, 22, 420, 2.3, 450, 25.0, "Resists HCl/HF/seawater; non-magnetic", "valve stems, pump shafts, fasteners"),
    ("ni-625", "Inconel 625 (solution treated)", "Nickel", "metal", 8440, 210, 0.30, 480, 860, 35, "250 HB", 380, 12.8, 11, 410, 0.9, 900, 45.0, "As-welded properties; cryo to 900°C", "marine, exhaust, downhole"),
    ("ni-718", "Inconel 718 (aged)", "Nickel", "metal", 8190, 210, 0.30, 1030, 1240, 12, "375 HB", 690, 13.0, 11, 435, 1.0, 700, 60.0, "AMS 5662 standard; turbine discs/fasteners", "turbines, downhole tools, rockets"),
    ("ni-x750", "Inconel X-750 (aged)", "Nickel", "metal", 8280, 217, 0.30, 900, 1100, 15, "40 HRC", 550, 13.0, 12, 440, 0.9, 700, 55.0, "Springs to 700°C; turbine components", "springs, retainer rings"),
    ("ni-c276", "Hastelloy C-276", "Nickel", "metal", 8890, 211, 0.30, 350, 710, 40, "95 HRB", 300, 11.3, 11, 400, 0.9, 800, 90.0, "The corrosion alloy — wet Cl₂, acids", "reactors, scrubbers, pickling"),
    ("ni-200", "Nickel 200 (annealed)", "Nickel", "metal", 8900, 205, 0.31, 200, 400, 40, "70 HRB", 170, 13.4, 90, 440, 12, 350, 20.0, "High purity; alkaline service, electronics", "caustic evaporators, battery tabs"),
    # ---- titanium & refractory ----------------------------------------------
    ("ti-gr2", "Titanium Grade 2 (annealed)", "Titanium", "metal", 4510, 105, 0.34, 275, 400, 20, "95 HRB", 260, 9.0, 17, 520, 1.8, 350, 15.0, "CP titanium — corrosion champion, weldable", "chemical, marine, airframe"),
    ("ti-64", "Ti-6Al-4V (annealed)", "Titanium", "metal", 4430, 114, 0.34, 880, 950, 12, "334 HB", 550, 8.6, 6.7, 560, 0.6, 400, 30.0, "α+β workhorse; fatigue + fracture tolerant", "aero, implants, race rods"),
    ("ref-w", "Tungsten (sintered)", "Refractory", "metal", 19250, 411, 0.28, 550, 550, 5, "340 HB", None, 4.5, 174, 134, 31, 2000, 40.0, "Highest melting metal (3422°C); brittle at RT", "ballast, X-ray targets, electrodes"),
    ("ref-mo", "Molybdenum", "Refractory", "metal", 10280, 329, 0.31, 450, 490, 10, "—", None, 4.8, 138, 251, 25, 1500, 35.0, "Oxidizes >400°C in air — vacuum/high-purity use", "furnaces, sintering, semicon"),
    ("ref-st6", "Stellite 6 (overlay)", "Refractory", "metal", 8800, 230, 0.30, 450, 700, 5, "450 HB", None, 13.0, 14, 410, 1.2, 600, 60.0, "Co-Cr wear/corrosion overlay; work-hardens", "valve seats, hardfacing"),
    # ---- light metals & solders ----------------------------------------------
    ("mg-az31", "Magnesium AZ31B-H24", "Magnesium", "metal", 1770, 45, 0.35, 160, 260, 10, "55 HB", 80, 26.0, 55, 1020, 17, 120, 7.0, "Lightest structural metal; flammable chips — melt-safe handling", "cases, seats, brackets"),
    ("zn-zamak3", "Zamak 3 (ZnAl4)", "Zinc", "metal", 6600, 85, 0.29, 250, 330, 7, "90 HB", 110, 27.0, 100, 400, 8, 100, 4.0, "Die-casting alloy; good plating base", "housings, hardware, toys"),
    ("pb-lead", "Lead (annealed)", "Lead", "metal", 11340, 16, 0.44, 10, 15, 50, "—", None, 29.0, 35, 128, 4.8, 150, 2.5, "Radiation shielding, acoustic damping, ballast", "shielding, ballast, bearings"),
    ("sol-sac305", "Solder SAC305 (lead-free)", "Solder", "metal", 7400, 52, 0.35, 30, 45, 30, "—", None, 21.0, 58, 230, 7, 100, 70.0, "Liquidus 217°C; creeps above ~100°C load", "electronics assembly"),
    ("sol-sn63", "Solder Sn63/Pb37 (eutectic)", "Solder", "metal", 8500, 30, 0.38, 25, 45, 35, "—", None, 23.0, 51, 130, 7, 100, 25.0, "Eutectic 183°C — best wetting; RoHS-exempt uses", "electronics, plating"),
    # ---- polymers -------------------------------------------------------------
    ("pe-abs", "ABS", "Polymer", "polymer", 1050, 2.3, 0.35, 40, 43, 25, "R100", None, 90, 0.20, 1300, 0, 85, 3.0, "Tough, printable, machinable; not UV stable", "housings, prototypes, toys"),
    ("pe-pc", "Polycarbonate", "Polymer", "polymer", 1200, 2.3, 0.37, 58, 65, 60, "M70", None, 65, 0.20, 1250, 0, 135, 5.0, "Transparent + very tough; notched-impact star", "lenses, guards, glazing"),
    ("pe-pmma", "Acrylic PMMA", "Polymer", "polymer", 1190, 3.2, 0.37, 62, 70, 3, "M50", None, 70, 0.19, 1470, 0, 85, 4.5, "Glass-clear, weatherable; brittle", "windows, light covers, tanks"),
    ("pe-pom", "POM Acetal (homopolymer)", "Polymer", "polymer", 1410, 2.9, 0.35, 55, 70, 25, "M80", None, 95, 0.31, 1500, 0, 105, 5.5, "Low friction + fatigue; gears & bearings classic", "gears, clips, bearings"),
    ("pe-pa66", "Nylon PA66 (dry)", "Polymer", "polymer", 1140, 2.8, 0.39, 50, 80, 30, "R110", None, 85, 0.25, 1700, 0, 85, 4.5, "Absorbs moisture → grows ~1%; self-lubricating", "gears, bushings, connectors"),
    ("pe-ptfe", "PTFE (virgin)", "Polymer", "polymer", 2200, 0.40, 0.46, 15, 25, 250, "Shore D 55", None, 120, 0.25, 1000, 0, 260, 12.0, "μ≈0.05 lowest friction; cold-flows; fully inert", "seals, bearings, linings"),
    ("pe-uhmw", "UHMW-PE", "Polymer", "polymer", 940, 0.90, 0.46, 25, 40, 350, "Shore D 60", None, 180, 0.45, 2000, 0, 80, 4.5, "Highest impact/abrasion resistance of polymers", "chutes, liners, wear strips"),
    ("pe-hdpe", "HDPE", "Polymer", "polymer", 955, 1.10, 0.42, 26, 33, 400, "Shore D 62", None, 150, 0.45, 2000, 0, 80, 2.0, "Chemical tank standard; weldable thermoplastic", "tanks, pipes, cutting boards"),
    ("pe-pp", "Polypropylene (homopolymer)", "Polymer", "polymer", 905, 1.50, 0.42, 33, 35, 400, "Shore D 70", None, 130, 0.22, 1900, 0, 80, 2.0, "Lightest commodity plastic; fatigue-resistant hinges", "living hinges, containers"),
    ("pe-peek", "PEEK", "Polymer", "polymer", 1300, 3.90, 0.36, 96, 100, 18, "M90", None, 47, 0.25, 1300, 0, 250, 90.0, "Metal-replacing performance polymer; sterilizable", "aero, semicon, implants"),
    ("pe-pei", "PEI Ultem 1000", "Polymer", "polymer", 1270, 3.00, 0.38, 95, 105, 50, "M100", None, 54, 0.27, 1400, 0, 200, 45.0, "Inherently flame-retardant, transparent amber", "medical, FPD, aero interiors"),
    ("pe-pvdf", "PVDF", "Polymer", "polymer", 1780, 2.40, 0.38, 45, 50, 150, "Shore D 70", None, 120, 0.19, 1300, 0, 150, 25.0, "Fluoropolymer; piezo grades, chemical lining", "coatings, sensors, tubing"),
    ("pe-epoxy", "Epoxy (cast, neat)", "Polymer", "polymer", 1150, 3.00, 0.38, 45, 50, 5, "Shore D 80", None, 55, 0.20, 1200, 0, 120, 10.0, "Adhesive/casting/matrix; Tg depends on cure", "adhesives, potting, CFRP matrix"),
    ("pe-silicone", "Silicone rubber", "Polymer", "elastomer", 1150, 0.005, 0.48, 3, 8, 300, "Shore A 40", None, 250, 0.27, 1400, 0, 200, 15.0, "Food/medical grade; −60…200°C; not tear-proof", "gaskets, seals, keypads"),
    ("pe-nbr", "NBR Nitrile rubber", "Polymer", "elastomer", 1250, 0.010, 0.49, 8, 18, 350, "Shore A 70", None, 200, 0.17, 1800, 0, 110, 8.0, "Oil/fuel resistant; not ozone-resistant", "O-rings, fuel hose, seals"),
    ("pe-tpu", "TPU (ester, 85A)", "Polymer", "elastomer", 1210, 0.030, 0.45, 25, 45, 500, "Shore A 85", None, 150, 0.20, 1800, 0, 90, 12.0, "Abrasion + tear resistant; flexible parts", "wheels, tubing, grips"),
    # ---- ceramics --------------------------------------------------------------
    ("cer-al2o3-96", "Alumina 96%", "Ceramic", "ceramic", 3800, 310, 0.22, None, 300, None, "1500 HV", None, 7.5, 26, 880, 0, 1600, 12.0, "Flexural 300 MPa; compressive ~2000 — design in compression", "substrates, wear, armor, insulators"),
    ("cer-al2o3-995", "Alumina 99.5%", "Ceramic", "ceramic", 3880, 335, 0.22, None, 300, None, "1550 HV", None, 7.1, 30, 880, 0, 1600, 30.0, "Higher purity = better insulation + thermal", "semicon, laser, bio-ceramics"),
    ("cer-sic", "Silicon Carbide (sintered)", "Ceramic", "ceramic", 3100, 390, 0.15, None, 400, None, "2500 HV", None, 4.3, 160, 750, 0, 1600, 60.0, "Stiff, light, high-k; seals & heat exchangers", "seals, exchangers, armor, semicon"),
    ("cer-sin", "Silicon Nitride", "Ceramic", "ceramic", 3200, 300, 0.27, None, 800, None, "1500 HV", None, 3.2, 25, 700, 0, 1300, 80.0, "Thermal-shock resistant; bearing balls, rotors", "bearings, turbine, cutting tools"),
    ("cer-zta", "Zirconia Y-TZP", "Ceramic", "ceramic", 6050, 210, 0.31, None, 1000, None, "1300 HV", None, 10.5, 2.5, 460, 0, 1000, 50.0, "Transformation-toughened; lowest-k structural ceramic", "knives, dental, ODI, bearings"),
    ("cer-glass", "Soda-lime glass", "Ceramic", "ceramic", 2500, 70, 0.22, None, 50, None, "5.5 Mohs", None, 9.0, 1.0, 800, 0, 400, 1.5, "Tensile = flaw-limited; compressive ~1000 MPa", "windows, glazing, containers"),
    ("cer-pyrex", "Borosilicate 3.3", "Ceramic", "ceramic", 2230, 64, 0.20, None, 50, None, "5.6 Mohs", None, 3.3, 1.14, 830, 0, 500, 4.0, "Low expansion — thermal shock resistant", "lab glass, cookware, viewports"),
    # ---- composites --------------------------------------------------------------
    ("cf-cfrp-ud", "CFRP UD (T700/epoxy)", "Composite", "composite", 1550, 140, 0.30, None, 2200, 1.5, "—", 1100, 0.0, 8, 800, 0, 120, 30.0, "Anisotropic: E2 ~10 GPa, G12 ~7; CTE 0 axial / 30 transverse", "aero, racing, drones"),
    ("cf-cfrp-woven", "CFRP 5-harness weave", "Composite", "composite", 1580, 65, 0.30, None, 400, 1.4, "—", 300, 3.0, 5, 850, 0, 120, 35.0, "Balanced weave ~55-65 GPa both directions", "fairings, cosmetic aero, marine"),
    ("cf-gfrp", "GFRP (E-glass/epoxy ~55%)", "Composite", "composite", 1900, 20, 0.30, None, 350, 2.5, "—", 120, 12.0, 0.8, 1100, 0, 130, 8.0, "Cheap, tough, RF-transparent", "hulls, panels, tanks, enclosures"),
    ("cf-aramid", "Aramid/epoxy (Kevlar 49 UD)", "Composite", "composite", 1390, 65, 0.30, None, 1500, 2.5, "—", 500, -2.0, 0.5, 1200, 0, 130, 60.0, "Ballistic champion; compressive weak; UV degrades", "ballistic, rope, race bodies"),
    ("cf-alsic", "Al-SiC MMC (20% SiC/6061)", "Composite", "composite", 2800, 105, 0.32, 250, 300, 3, "—", None, 12.0, 180, 800, 20, 250, 40.0, "Near-CTE-matched, stiff, wear resistant", "precision fixtures, heat sinks"),
    ("cf-concrete", "Concrete C30/37", "Composite", "composite", 2350, 34, 0.20, None, 30, None, "—", None, 10.0, 1.7, 880, 0, 600, 0.15, "UTS slot = compressive 30 MPa; tensile ~3 MPa — reinforce it", "foundations, slabs, walls"),
]


def _db() -> List[Dict[str, Any]]:
    out = []
    for row in _RAW:
        d = dict(zip(_KEYS, row))
        d["G"] = round(d["E"] / (2 * (1 + d["nu"])), 2) if d["E"] else None
        out.append(d)
    return out


MATERIALS: Dict[str, Dict[str, Any]] = {m["id"]: m for m in _db()}


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@router.get("/api/matdb/materials")
async def matdb_materials():
    mats = _db()
    families = sorted({m["family"] for m in mats})
    classes = sorted({m["cls"] for m in mats})
    return {"count": len(mats), "families": families, "classes": classes, "materials": mats}


@router.get("/api/matdb/materials/{material_id}")
async def matdb_material_one(material_id: str):
    m = MATERIALS.get(material_id)
    if not m:
        raise HTTPException(status_code=404, detail=f"No material '{material_id}'")
    return m


class MixComponent(BaseModel):
    id: str = Field(..., min_length=1)
    weight_pct: float = Field(..., gt=0, le=100)


class MixRequest(BaseModel):
    components: List[MixComponent] = Field(..., min_length=1)


@router.post("/api/matdb/mix")
async def matdb_mix(req: MixRequest):
    comps = []
    for c in req.components:
        m = MATERIALS.get(c.id)
        if not m:
            raise HTTPException(status_code=404, detail=f"No material '{c.id}'")
        comps.append((m, float(c.weight_pct)))
    total = sum(w for _, w in comps)
    w = [wi / total for _, wi in comps]  # normalized mass fractions

    notes: List[str] = []
    if abs(total - 100.0) > 1e-6:
        notes.append(f"Normalized from {total:.1f}% to 100%.")

    # density — specific-volume additivity (mass fractions)
    rho = 1.0 / sum(wi / mi["rho"] for (mi, _), wi in zip(comps, w))

    # modulus — Voigt (upper) / Reuss (lower) bounds
    e_voigt = sum(wi * mi["E"] for (mi, _), wi in zip(comps, w))
    e_reuss = 1.0 / sum(wi / mi["E"] for (mi, _), wi in zip(comps, w) if mi["E"] > 0)
    classes = {mi["cls"] for mi, _ in comps}
    if not classes <= {"metal", "ceramic"}:
        notes.append("Mixed classes (metal+polymer+…) — Voigt/Reuss are rough bounds; real coupling needs Eshelby/Mori-Tanaka.")
    elif "ceramic" in classes and len(comps) > 1:
        notes.append("Metal+ceramic CTE mismatch — watch thermal residual stress on cooling from processing.")
    if len(comps) > 1 and all(mi["cls"] == "metal" for mi, _ in comps):
        notes.append("Alloy blend: rule of mixtures ignores phase morphology (lattice vs particulate give different E).")

    # Wiener bounds + geometric mean for k and electrical conductivity
    def wiener(key: str):
        vals = [(mi[key], wi) for (mi, _), wi in zip(comps, w)]
        par = sum(v * f for v, f in vals)                       # parallel (upper)
        pos = [(v, f) for v, f in vals if v > 0]
        ser = 1.0 / sum(f / v for v, f in pos) if len(pos) == len(vals) else None
        gm = math.exp(sum(f * math.log(v) for v, f in pos)) if len(pos) == len(vals) else None
        return par, ser, gm

    k_par, k_ser, k_gm = wiener("k")
    ec_par, ec_ser, ec_gm = wiener("ec")

    # linear-mix properties
    cte = sum(wi * mi["cte"] for (mi, _), wi in zip(comps, w))
    cp = sum(wi * mi["cp"] for (mi, _), wi in zip(comps, w))
    nu = sum(wi * mi["nu"] for (mi, _), wi in zip(comps, w))
    tmax = min(mi["tmax"] for mi, _ in comps)  # weakest link
    tmax_owner = min(comps, key=lambda cw: cw[0]["tmax"])[0]["name"]
    cost = sum(wi * mi["cost"] for (mi, _), wi in zip(comps, w))

    def rnd(x, d=2):
        return None if x is None or not math.isfinite(x) else round(x, d)

    outputs = [
        {"label": "Density", "value": rnd(rho, 0), "unit": "kg/m³", "note": "specific-volume additivity"},
        {"label": "E (Voigt upper)", "value": rnd(e_voigt, 1), "unit": "GPa", "note": "iso-strain"},
        {"label": "E (Reuss lower)", "value": rnd(e_reuss, 1), "unit": "GPa", "note": "iso-stress"},
        {"label": "Poisson ν", "value": rnd(nu, 3), "unit": "—", "note": "linear estimate"},
        {"label": "CTE", "value": rnd(cte, 1), "unit": "µm/m·K", "note": "linear mix"},
        {"label": "k parallel (upper)", "value": rnd(k_par, 2), "unit": "W/m·K", "note": "Wiener"},
        {"label": "k series (lower)", "value": rnd(k_ser, 2), "unit": "W/m·K", "note": "Wiener"},
        {"label": "k geometric mean", "value": rnd(k_gm, 2), "unit": "W/m·K", "note": ""},
        {"label": "Electrical σ (upper)", "value": rnd(ec_par, 2), "unit": "MS/m", "note": "Wiener"},
        {"label": "Electrical σ (lower)", "value": rnd(ec_ser, 3), "unit": "MS/m", "note": ""},
        {"label": "Heat capacity cp", "value": rnd(cp, 0), "unit": "J/kg·K", "note": "mass-weighted"},
        {"label": "Max service temp", "value": rnd(tmax, 0), "unit": "°C", "note": f"weakest link: {tmax_owner}"},
        {"label": "Blend cost", "value": rnd(cost, 2), "unit": "$/kg", "note": "mass-weighted"},
    ]
    return {
        "status": "success",
        "components": [{"id": mi["id"], "name": mi["name"], "weight_pct": round(wi * 100, 2)}
                       for (mi, _), wi in zip(comps, w)],
        "outputs": outputs,
        "notes": notes,
        "source": "rule of mixtures (Voigt/Reuss/Wiener bounds)",
    }


@router.get("/api/matdb/elements")
async def matdb_elements():
    """Mendeleev periodic-table property sheet (MIT-licensed library)."""
    try:
        import mendeleev
    except ImportError:
        raise HTTPException(status_code=503, detail="mendeleev not installed")

    elements = []
    for z in range(1, 95):
        el = mendeleev.element(z)
        if el is None:
            continue
        def f(x, digits=3):
            if x is None:
                return None
            try:
                x = float(x)
            except (TypeError, ValueError):
                return None
            if math.isnan(x) or math.isinf(x):
                return None
            return round(x, digits)
        elements.append({
            "z": el.atomic_number,
            "symbol": el.symbol,
            "name": el.name,
            "series": el.series,
            "block": el.block,
            "group": el.group_id,
            "period": el.period,
            "density_g_cm3": f(el.density),
            "melting_k": f(el.melting_point, 1),
            "boiling_k": f(el.boiling_point, 1),
            "thermal_cond_w_mk": f(el.thermal_conductivity),
            "specific_heat_j_mk": f(el.specific_heat, 4),
            "fusion_heat_kj_mol": f(el.fusion_heat, 2),
            "abundance_crust_ppm": f(el.abundance_crust, 1),
            "atomic_radius_pm": f(el.atomic_radius, 1),
            "electronegativity": f(el.en_pauling, 3),
            "price_per_kg": f(el.price_per_kg, 4),
            "top_3_producers": el.top_3_producers,
        })
    return {"count": len(elements), "source": "mendeleev 1.4 (MIT)", "elements": elements}


@router.get("/api/matdb/status")
async def matdb_status():
    try:
        import mendeleev  # noqa: F401
        mend_ok = True
    except ImportError:
        mend_ok = False
    return {
        "status": "healthy",
        "materials_count": len(MATERIALS),
        "families": sorted({m["family"] for m in MATERIALS.values()}),
        "mendeleev": mend_ok,
        "kb_seed": "data/knowledge/materials.json (48 entries) remains the KB source; this DB extends it",
    }