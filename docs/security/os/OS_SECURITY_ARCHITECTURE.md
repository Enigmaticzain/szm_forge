# SZM Engineering OS — security architecture (proposal)

A dedicated, defensively configured operating system through which users run SZM
Forge and SZM_AI. This is a specification and threat model; **no OS was installed,
no firmware or partition table was touched, and nothing on the founder's machine
was modified.**

## Foundation options

| Option | Update lifecycle | Hardware/driver coverage | Secure Boot | Immutable/signed images | App sandboxing | Atomic + rollback | Notes |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **Fedora Silverblue / Kinoite** (rpm-ostree + Flatpak) | ~13 months per release, frequent atomic updates | very good, modern GPUs | supported (shim + signed images) | yes: signed OSTree commits | Flatpak (bubblewrap) + toolbx | yes (`rpm-ostree rollback`) | best balance for engineering desktops; NVIDIA works via rpm-fusion driver layering |
| **openSUSE MicroOS / Aeon** | rolling, snapshot-based | very good | supported | signed snapshots (btrfs) | Flatpak + podman | yes (snapper rollback) | strong rollback story, rolling risk |
| **Ubuntu Core** | 10+ years per snap channel, tightly controlled | snap-first; classic desktop is awkward | supported | signed snaps | strict snap confinement | yes (snap revert) | excellent update security, weakest for arbitrary engineering apps |
| **NixOS** | rolling per channel | good, more manual | supported | reproducible, signed closures | strong (namespaces) | yes (generations) | excellent reproducibility, steeper maintenance |
| **Endless/ChromeOS-style image** | vendor dependent | limited | yes | yes | yes | yes | not appropriate: poor engineering-app compatibility |

**Recommendation: Fedora Silverblue (or Kinoite) as the primary foundation**, with
openSUSE MicroOS as the fallback if rpm-ostree/NVIDIA layering proves painful, and
NixOS only if reproducible builds of the CAD stack become the dominant requirement.

## Target architecture

```
 UEFI Secure Boot (owner-enrolled keys)
        │  verifies
        ▼
 signed kernel + initramfs  ──►  dm-verity over read-only root (OSTree)
        │
        ├── immutable system image (signed commits, atomic switch, rollback)
        ├── /var  (state)         encrypted, LUKS2 + TPM-bound key + recovery phrase
        ├── /home (user data)     encrypted separately from projects
        │      └── ~/SZM/projects  user-owned, exportable, backed up independently
        ├── Flatpak applications  sandboxed, per-app permissions (flatpak override)
        │      ├── com.szm.Forge     (filesystem=home:ro + explicit project portal)
        │      └── com.szm.AI        (network=localhost only, no host filesystem)
        └── privileged services    minimal set, all loopback, all with systemd units
                                   and explicit sandboxing directives
```

Design decisions:

1. **Verified boot chain.** UEFI Secure Boot with owner-enrolled keys (or
   vendor-signed shim + our MOK). Kernel and initramfs are signed; the image
   carries a signed commit.
2. **Integrity of the system.** dm-verity (or btrfs+fs-verity) over the read-only
   system; any modification fails closed.
3. **Atomic updates with rollback.** Image-based deployment; the previous image
   stays bootable. Update metadata is signed; a failed boot falls back
   automatically after N attempts.
4. **Encrypted user storage.** LUKS2 for `/var` and `/home`; TPM unlock where
   available with an offline recovery phrase stored separately. Projects are
   encrypted at rest and exportable without the OS.
5. **Separation of system, application and project data.** System image is
   read-only; applications are sandboxed packages; projects live in user space and
   are never required to boot the system.
6. **Minimum privileged services.** The CAD kernel service, AI service and bridge
   run as *user* services (systemd `--user`) bound to loopback, with
   `NoNewPrivileges`, `PrivateTmp`, `ProtectSystem=strict`, `ProtectHome=read-only`
   except the project directory, and a seccomp allowlist.
7. **Application sandboxing.** Flatpak with explicit portals: file access only to
   the chosen project directory; no `--filesystem=host`; no network for the CAD
   kernel app; `localhost` networking only for the AI app.
8. **Restricted plugin execution.** Plugins are separate sandboxed packages with
   declared permissions; loading an unreviewed plugin is refused by default.
9. **Verified application packages.** Flatpak/OSTree refs signed with the SZM key;
   installation verifies signatures; no `--no-gpg-verify`.
10. **Secure update metadata (TUF-style).** Signed metadata with rollback and
    freeze protection; version monotonicity enforced by the client.
11. **Offline recovery.** A recovery partition/image with: image rollback, project
    export, key recovery, and a documented offline procedure that does not need
    network access.
12. **Emergency security updates.** A fast-track channel for critical fixes:
    signed, minimal-delta, and force-installable through the protected update
    service.

## What SZM_AI's security agent owns

Only AI-service isolation and integration: model service permissions, sandbox
profile for the AI app, IPC between SZM_AI and the model runtime, and where model
weights live (encrypted, user-scoped, verified by hash). The OS architecture above
is owned by the Forge security workstream.

## Non-goals

- Writing a kernel or bootloader.
- Supporting arbitrary unsigned third-party drivers by default.
- A fully locked-down system that cannot run engineering software: usability for
  CAD/simulation is a hard requirement, so sandboxing is permission-based rather
  than all-or-nothing.
