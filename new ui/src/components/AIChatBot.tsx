import { materialSelectionForOccurrence } from '../offline/partContract';
import React, { useState, useRef, useEffect, useMemo } from 'react';
import { Bot, User, Sparkles, Command, ArrowRight, Loader } from 'lucide-react';
import { useProject } from '../store/ProjectContext';
import { useForgeStore } from '../store/ForgeStoreContext';
import { useBackend } from '../store/BackendContext';
import { queryGraphRAG } from '../services/forgeApi';
import {
  answerPartMass,
  describePartAnswer,
  formatPartNumber,
  isPartMassQuestion,
  parseDensityFollowUp,
  type PartAnswerResult,
  type PartDensityAssumption,
  type PartMeasurement,
} from '../ai/partAnswer';
import { buildMaterialOptions, buildPartEvidenceInput, createPartEvidenceResolver, inspectorUnit } from './BodyDesign/partEvidence';

interface Message {
  id: string;
  type: 'user' | 'ai';
  text: string;
  timestamp: string;
  matchedTerms?: string[];
  partAnswer?: PartAnswerResult;
}

export interface AIChatBotProps {
  /** Supply a measurement adapter, or pass null for explicitly offline use. */
  measurement?: PartMeasurement | null;
}

interface DensityFollowUp {
  occurrenceId: string;
  partFingerprint: string;
  partName: string;
}

const actionChips = [
  "Review the current assembly for high-risk joints",
  "Suggest a material trade-off for this design",
  "Explain the next simulation step",
  "Recommend a weight-saving optimization",
  "Check safety factors and failure modes",
  "Summarize the current engineering context"
];

// Remote knowledge queries are kept separate from deterministic local part
// calculations. No canned engineering answer is presented as a model result.

export const AIChatBot: React.FC<AIChatBotProps> = ({ measurement }) => {
  // Keep request ownership local so the inspector and chat cannot cancel each other's requests.
  const resolver = useMemo(() => createPartEvidenceResolver(), []);
  const { bodyParts: sceneParts, customMaterials, partContract } = useProject();
  const bodyParts = useMemo(() => sceneParts.map(part => ({ ...part,
    materialSelection: materialSelectionForOccurrence(partContract, `occ-${part.id}`),
  })), [sceneParts, partContract]);
  const materialOptions = useMemo(() => buildMaterialOptions(customMaterials), [customMaterials]);
  const { setWorkspace } = useForgeStore();
  const backend = useBackend();
  const remoteLinked = backend.remoteEnabled === true && backend.remoteReachable === true;

  const [selectedPartId, setSelectedPartId] = useState(() => bodyParts[0]?.id ?? '');
  const [densityFollowUp, setDensityFollowUp] = useState<DensityFollowUp | null>(null);
  const [messages, setMessages] = useState<Message[]>([
    {
      id: 'msg-1',
      type: 'ai',
      text: 'Local project tools are ready. Remote AI availability is shown below; local part-mass calculations do not require a remote account.',
      timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
    }
  ]);
  const [inputValue, setInputValue] = useState('');
  const [isTyping, setIsTyping] = useState(false);
  const messagesEndRef = useRef<HTMLDivElement | null>(null);
  const requestRef = useRef<{ token: number; controller: AbortController } | null>(null);
  const requestSequence = useRef(0);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages, isTyping]);

  /** Occurrence revisions for the live project, computed through the 3.003 adapter. */
  const currentFingerprints = useMemo(() => {
    const fingerprints: Record<string, string> = {};
    for (const part of bodyParts) {
      const input = buildPartEvidenceInput(part, materialOptions);
      if (input) fingerprints[part.id] = input.fingerprint;
    }
    return fingerprints;
  }, [bodyParts, materialOptions]);

  const fingerprintsRef = useRef(currentFingerprints);
  fingerprintsRef.current = currentFingerprints;

  /** Any project input change invalidates an in-flight part answer. */
  const projectIdentity = useMemo(
    () => JSON.stringify(currentFingerprints),
    [currentFingerprints],
  );

  useEffect(() => {
    requestRef.current?.controller.abort();
    requestRef.current = null;
  }, [projectIdentity, selectedPartId]);

  useEffect(() => () => {
    requestRef.current?.controller.abort();
  }, []);

  useEffect(() => {
    if (!bodyParts.some(part => part.id === selectedPartId)) {
      setSelectedPartId(bodyParts[0]?.id ?? '');
    }
  }, [bodyParts, selectedPartId]);

  const pushPartAnswer = (result: PartAnswerResult) => {
    const answer: Message = {
      id: `part-answer-${Date.now()}-${Math.random().toString(36).slice(2)}`,
      type: 'ai',
      text: describePartAnswer(result),
      timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
      matchedTerms: ['local-calculation', 'part-mass'],
      partAnswer: result,
    };
    setMessages(previous => [...previous, answer]);
  };

  /**
   * Resolve one occurrence locally. A new question aborts the previous request,
   * and a reply whose identity is no longer current is dropped before it can
   * replace the newer answer.
   */
  const askPartMass = async (occurrenceId: string, density?: PartDensityAssumption) => {
    requestRef.current?.controller.abort();
    const controller = new AbortController();
    const token = requestSequence.current + 1;
    requestSequence.current = token;
    requestRef.current = { token, controller };

    const part = bodyParts.find(candidate => candidate.id === occurrenceId);
    const result = await answerPartMass(part, {
      materials: materialOptions,
      density,
      signal: controller.signal,
      measure: measurement === undefined ? resolver.resolve : measurement ?? undefined,
    });

    if (controller.signal.aborted || token !== requestSequence.current) return;
    if (result.status === 'unavailable' && result.issue === 'cancelled') return;
    if (result.status === 'resolved' && fingerprintsRef.current[result.occurrenceId] !== result.partFingerprint) return;

    requestRef.current = null;
    if (result.status === 'needs-density') {
      setDensityFollowUp({
        occurrenceId: result.occurrenceId,
        partFingerprint: result.partFingerprint,
        partName: result.partName,
      });
    } else {
      setDensityFollowUp(null);
    }
    pushPartAnswer(result);
  };

  const recalculate = (result: PartAnswerResult) => {
    if (result.status === 'unavailable') return;
    const assumption: PartDensityAssumption | undefined = result.density?.assumed
      ? { densityKgM3: result.density.value, source: result.density.source }
      : undefined;
    void askPartMass(result.occurrenceId, assumption);
  };

  const handleSend = (text: string) => {
    if (!text.trim()) return;

    const newUserMsg: Message = {
      id: `msg-${Date.now()}`,
      type: 'user',
      text,
      timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
    };

    setMessages(prev => [...prev, newUserMsg]);
    setInputValue('');

    if (densityFollowUp) {
      const waitingPart = bodyParts.find(part => part.id === densityFollowUp.occurrenceId);
      const currentFingerprint = waitingPart
        ? buildPartEvidenceInput(waitingPart, materialOptions)?.fingerprint ?? null
        : null;
      const unchanged = currentFingerprint !== null && currentFingerprint === densityFollowUp.partFingerprint;
      const density = parseDensityFollowUp(text);

      if (density !== null && unchanged) {
        setDensityFollowUp(null);
        void askPartMass(densityFollowUp.occurrenceId, {
          densityKgM3: density,
          source: `User-provided follow-up: ${formatPartNumber(density)} kg/m³ (not saved)`,
        });
        return;
      }

      setDensityFollowUp(null);
      if (density !== null) {
        // The value arrived after the occurrence changed; it is never applied to another part.
        pushPartAnswer({
          status: 'unavailable',
          issue: 'cancelled',
          method: { id: 'analytic-solid', label: 'Local density follow-up' },
          message: 'The selected part changed while its density was being clarified. Ask about its mass again to use the current project inputs. No material was assumed.',
          occurrenceId: densityFollowUp.occurrenceId,
          partName: densityFollowUp.partName,
          evidenceRevision: `part-${densityFollowUp.partFingerprint}`,
        });
        return;
      }
      // Not a density value: fall through to the normal question routes.
    }

    // The requested project fact is resolved locally before any canned answer
    // or GraphRAG request can run.
    if (isPartMassQuestion(text)) {
      void askPartMass(selectedPartId);
      return;
    }

    setIsTyping(true);

    // Non-part questions use the remote knowledge service only. If it is not
    // available, say so instead of returning generic guidance as an AI answer.
    const fetchResponse = async () => {
      if (!remoteLinked) {
        const newAiMsg: Message = {
          id: `msg-${Date.now() + 1}`,
          type: 'ai',
          text: 'Remote AI reasoning is unavailable in offline mode. Local project and part-mass tools remain available.',
          timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
        };
        setMessages(previous => [...previous, newAiMsg]);
        setIsTyping(false);
        return;
      }

      let responseText: string;
      let matchedTerms: string[] | undefined;
      try {
        const data = await queryGraphRAG(text);
        if (!data || data.status === 'unavailable' || data.status === 'fallback' || data.error) {
          throw new Error(data?.error || 'The knowledge service is unavailable');
        }
        if (typeof data.answer !== 'string' || !data.answer.trim()) {
          throw new Error('The knowledge service returned no validated answer');
        }
        responseText = data.answer;
        if (Array.isArray(data.matchedTerms)) {
          matchedTerms = data.matchedTerms.filter((term: unknown): term is string => typeof term === 'string');
        }
      } catch (error) {
        responseText = `Remote AI reasoning unavailable: ${error instanceof Error ? error.message : String(error)}`;
      }

      const newAiMsg: Message = {
        id: `msg-${Date.now() + 1}`,
        type: 'ai',
        text: responseText,
        timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
        matchedTerms,
      };
      setMessages(previous => [...previous, newAiMsg]);
      setIsTyping(false);
    };

    void fetchResponse();
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === 'Enter') {
      handleSend(inputValue);
    }
  };

  const nameCounts = bodyParts.reduce<Record<string, number>>((counts, part) => {
    counts[part.name] = (counts[part.name] ?? 0) + 1;
    return counts;
  }, {});
  const selectedPart = bodyParts.find(part => part.id === selectedPartId);
  const selectedUnit = selectedPart ? inspectorUnit(selectedPart) : null;

  const renderEvidenceCard = (result: PartAnswerResult) => {
    if (result.status === 'resolved') {
      const currentFingerprint = currentFingerprints[result.occurrenceId];
      const isHistorical = currentFingerprint === undefined || currentFingerprint !== result.partFingerprint;
      return (
        <div className="mt-2 w-full rounded border border-forge-accent/30 bg-forge-surface/40 p-2 text-[9px] font-mono" data-testid="part-answer-evidence">
          <div className="flex items-center justify-between gap-2">
            <span className="text-forge-green">LOCAL CALCULATION</span>
            <span className={isHistorical ? 'text-forge-yellow' : 'text-forge-text-muted'}>{isHistorical ? 'HISTORICAL' : 'CURRENT'}</span>
          </div>
          <div className="mt-1 text-forge-text">
            {formatPartNumber(result.massG)} {result.mass.unit} = {formatPartNumber(result.volumeMm3)} {result.units.volume} × {formatPartNumber(result.density.value)} {result.density.unit}
          </div>
          <div className="text-forge-text-muted">
            Dimensions: {formatPartNumber(result.geometry.dimensionsMm.x)} × {formatPartNumber(result.geometry.dimensionsMm.y)} × {formatPartNumber(result.geometry.dimensionsMm.z)} {result.units.dimensions} (authored {result.units.authored})
          </div>
          <div className="text-forge-text-muted">Occurrence: {result.occurrenceId}</div>
          <div className="text-forge-text-muted">Method: {result.method.label}</div>
          <div className="text-forge-text-muted">
            Density source: {result.density.source}
            <span className={result.density.sourceKind === 'stored-material' ? 'ml-1 text-forge-accent' : 'ml-1 text-forge-yellow'}>
              {result.density.sourceKind === 'explicit-assumption'
                ? 'EXPLICIT ASSUMPTION — not stored'
                : result.density.sourceKind === 'unverified-catalogue'
                  ? 'UNVERIFIED CATALOGUE — REVIEW REQUIRED'
                  : 'AUTHORED PROJECT MATERIAL — ASSUMPTION'}
            </span>
          </div>
          <div className="text-forge-text-muted" title={result.inputFingerprint}>
            Evidence revision: {result.evidenceRevision} · part revision: {result.revision}
          </div>
          {result.notes.map(note => <div key={note} className="text-forge-text-dim">{note}</div>)}
          {isHistorical && (
            <div className="mt-1 text-forge-yellow">
              Project inputs changed or this occurrence was removed; this answer is historical.
            </div>
          )}
          <div className="mt-2 flex gap-2">
            {isHistorical && (
              <button type="button" onClick={() => recalculate(result)} className="text-forge-accent underline">
                Recalculate with current inputs
              </button>
            )}
            <button type="button" onClick={() => setWorkspace('geometry')} className="text-forge-accent underline">
              Inspect in Geometry Studio
            </button>
          </div>
        </div>
      );
    }

    return (
      <div className="mt-2 w-full rounded border border-forge-accent/30 bg-forge-surface/40 p-2 text-[9px] font-mono" data-testid="part-answer-evidence">
        <div className={result.status === 'needs-density' ? 'text-forge-yellow' : 'text-forge-red'}>
          {result.status === 'needs-density' ? 'LOCAL LOOKUP · DENSITY NEEDED' : 'LOCAL RESULT · UNAVAILABLE'}
        </div>
        <div className="mt-1 text-forge-text-muted">Method: {result.method.label}</div>
        {'occurrenceId' in result && result.occurrenceId && <div className="text-forge-text-muted">Occurrence: {result.occurrenceId}</div>}
        {'evidenceRevision' in result && result.evidenceRevision && (
          <div className="text-forge-text-muted" title={result.evidenceRevision}>
            Evidence revision: {result.evidenceRevision}
          </div>
        )}
        {'occurrenceId' in result && result.occurrenceId && (
          <button type="button" onClick={() => setWorkspace('geometry')} className="mt-2 text-forge-accent underline">
            Inspect in Geometry Studio
          </button>
        )}
      </div>
    );
  };

  return (
    <div className="h-full flex flex-col border-l border-forge-border/50 bg-forge-black relative">
      {/* Header */}
      <div className="min-h-[56px] border-b border-forge-border/40 px-4 py-2 flex items-center justify-between gap-3 flex-shrink-0 bg-forge-dark z-10">
        <div className="flex items-center gap-2">
          <Bot size={16} className="text-forge-purple flex-shrink-0" />
          <div>
            <div className="text-[11px] font-bold tracking-widest text-forge-text">SZM AI ASSISTANCE</div>
            <div className="text-[9px] font-mono text-forge-text-muted">LOCAL PROJECT TOOLS · REMOTE KNOWLEDGE</div>
          </div>
        </div>
        <div className="text-right font-mono text-[9px] text-forge-text-muted">
          <div>REMOTE AI</div>
          <div className={remoteLinked ? 'text-forge-green' : 'text-forge-warning'}>
            {remoteLinked ? 'LINKED' : backend.remoteEnabled ? 'UNAVAILABLE' : 'OFFLINE'}
          </div>
        </div>
      </div>

      {/* Messages Area */}
      <div className="flex-1 overflow-y-auto p-4 space-y-4 z-10 custom-scrollbar">
        {messages.map((msg) => (
          <div
            key={msg.id}
            className={`flex flex-col max-w-[85%] ${msg.type === 'user' ? 'ml-auto items-end' : 'mr-auto items-start'}`}
          >
            <div className="flex items-center gap-1.5 mb-1 opacity-70">
              {msg.type === 'ai' ? (
                <>
                  <Bot size={10} className="text-forge-purple" />
                  <span className="text-[8px] font-bold tracking-wider text-forge-purple">FORGE AI</span>
                </>
              ) : (
                <>
                  <span className="text-[8px] font-bold tracking-wider text-forge-accent">YOU</span>
                  <User size={10} className="text-forge-accent" />
                </>
              )}
              <span className="text-[8px] font-mono text-forge-text-dim ml-1">{msg.timestamp}</span>
            </div>
            <div
              className={`p-3 rounded-lg text-[11px] leading-relaxed relative whitespace-pre-wrap ${
                msg.type === 'user'
                  ? 'bg-forge-surface/80 border border-forge-border/50 text-forge-text rounded-tr-sm'
                  : 'bg-forge-purple/10 border border-forge-purple/30 text-forge-text shadow-[0_0_15px_rgba(168,85,247,0.05)] rounded-tl-sm'
              }`}
            >
              {msg.text}
            </div>
            {msg.partAnswer && renderEvidenceCard(msg.partAnswer)}
            {msg.type === 'ai' && msg.matchedTerms && msg.matchedTerms.length > 0 && (
              <div className="mt-1.5 flex flex-wrap gap-1" aria-label="Retrieved context terms">
                {msg.matchedTerms.slice(0, 4).map((term, i) => (
                  <span key={i} className="px-1 py-0.5 rounded text-[7px] bg-forge-purple/10 text-forge-purple border border-forge-purple/20">{term}</span>
                ))}
              </div>
            )}
          </div>
        ))}
        {isTyping && (
          <div className="flex flex-col max-w-[85%] mr-auto items-start animate-fade-in">
            <div className="flex items-center gap-1.5 mb-1 opacity-70">
              <Bot size={10} className="text-forge-purple" />
              <span className="text-[8px] font-bold tracking-wider text-forge-purple">FORGE AI</span>
            </div>
            <div className="p-3 rounded-lg bg-forge-purple/5 border border-forge-purple/20 rounded-tl-sm flex items-center gap-2">
              <Loader size={12} className="text-forge-purple animate-spin" />
              <span className="text-[10px] text-forge-text-dim">Processing engineering data...</span>
            </div>
          </div>
        )}
        <div ref={messagesEndRef} />
      </div>

      {/* Input Area */}
      <div className="p-4 border-t border-forge-border/40 bg-forge-dark/50 backdrop-blur-sm z-10">
        {/* Explicit occurrence picker: live selection in the mesh editor is local to that view. */}
        <div className="mb-3 flex items-center gap-2 text-[9px] font-mono text-forge-text-muted">
          <label className="flex min-w-0 flex-1 items-center gap-2" htmlFor="part-mass-picker">
            PART FOR LOCAL MASS QUESTIONS
            <select
              id="part-mass-picker"
              aria-label="Part for local mass questions"
              value={selectedPartId}
              onChange={(event) => {
                requestRef.current?.controller.abort();
                setDensityFollowUp(null);
                setSelectedPartId(event.target.value);
              }}
              className="min-w-0 flex-1 rounded border border-forge-border bg-forge-surface px-2 py-1 text-[10px] text-forge-text"
            >
              {bodyParts.length === 0 && <option value="">No project parts</option>}
              {bodyParts.map(part => (
                <option key={part.id} value={part.id}>
                  {nameCounts[part.name] > 1 ? `${part.name} — ${part.id}` : part.name}
                </option>
              ))}
            </select>
          </label>
          <span
            className={selectedUnit && !selectedUnit.known ? 'text-forge-yellow' : 'text-forge-text-dim'}
            title="Authored length unit recorded on this occurrence"
            data-testid="part-unit"
          >
            {selectedPart ? (selectedUnit?.known ? `UNIT: ${selectedUnit.unit}` : 'UNIT NOT RECORDED') : 'NO PART'}
          </span>
        </div>
        {densityFollowUp && (
          <div className="mb-2 text-[9px] text-forge-yellow">
            Density clarification is for occurrence {densityFollowUp.occurrenceId}; reply with a value in kg/m³ only.
          </div>
        )}
        {/* Quick Actions */}
        <div className="flex flex-wrap gap-2 mb-3">
          {actionChips.map((chip, i) => (
            <button
              key={i}
              onClick={() => handleSend(chip)}
              className="px-2 py-1 rounded text-[9px] font-medium text-forge-text-dim bg-forge-surface/50 border border-forge-border hover:border-forge-purple/40 hover:text-forge-text hover:bg-forge-purple/10 transition-all text-left flex items-center gap-1"
            >
              <Sparkles size={8} className="text-forge-purple" />
              {chip}
            </button>
          ))}
        </div>

        {/* Input Field */}
        <div className="relative group">
          <input
            type="text"
            value={inputValue}
            onChange={(e) => setInputValue(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="Ask Forge AI to analyze, optimize, or generate..."
            className="w-full bg-forge-surface/50 border border-forge-border/80 rounded-md py-2.5 pl-8 pr-10 text-[11px] text-forge-text placeholder:text-forge-text-muted focus:outline-none focus:border-forge-purple/50 focus:bg-forge-surface transition-all"
          />
          <Command size={12} className="absolute left-3 top-1/2 -translate-y-1/2 text-forge-text-muted" />
          <button
            onClick={() => handleSend(inputValue)}
            disabled={!inputValue.trim()}
            className="absolute right-2 top-1/2 -translate-y-1/2 p-1 rounded bg-forge-purple text-white disabled:opacity-50 disabled:cursor-not-allowed hover:bg-forge-purple/80 transition-colors shadow-[0_0_10px_rgba(168,85,247,0.3)]"
          >
            <ArrowRight size={12} />
          </button>
        </div>
      </div>
    </div>
  );
};
