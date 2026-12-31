import React, { useState } from 'react';
import { Activity, Globe, Signal, Wifi, Cpu, AlertTriangle, CheckCircle, XCircle } from 'lucide-react';
import { readOpcUa, startMqtt } from '../services/forgeApi';
import { useForgeStore } from '../store/ForgeStoreContext';
import { useSessionEvents } from '../store/SessionEventContext';
import { ToolButton } from './ui/ToolButton';

interface LogEntry { id: number; time: string; message: string; tone: 'info' | 'success' | 'error' }

/** Fleet uplink controls. No simulated machines, alerts, or remote actions. */
export const FleetCommand: React.FC = () => {
  const store = useForgeStore();
  const { addEvent } = useSessionEvents();
  const [mqttBroker, setMqttBroker] = useState('');
  const [opcuaEndpoint, setOpcuaEndpoint] = useState('');
  const [busy, setBusy] = useState<'mqtt' | 'opcua' | null>(null);
  const [connection, setConnection] = useState('No uplink connected');
  const [log, setLog] = useState<LogEntry[]>([]);

  const record = (message: string, tone: LogEntry['tone'] = 'info') => {
    const now = new Date();
    setLog(previous => [...previous.slice(-19), {
      id: now.getTime(),
      time: now.toLocaleTimeString(),
      message,
      tone,
    }]);
  };

  const handleMqtt = async () => {
    const [broker, rawPort] = mqttBroker.trim().split(':');
    const port = Number(rawPort ?? 1883);
    if (!broker || !Number.isInteger(port) || port < 1 || port > 65535) {
      store.showToast('Enter a valid MQTT broker in host:port form.', 'error');
      return;
    }
    setBusy('mqtt');
    try {
      const result = await startMqtt(broker, port);
      if (result?.status !== 'success') throw new Error(result?.error ?? 'MQTT service did not confirm a connection');
      const message = `MQTT subscriber started at ${broker}:${port}`;
      setConnection(message);
      record(message, 'success');
      addEvent('system', message, 'success');
      store.showToast(message, 'success');
    } catch (error) {
      const message = `MQTT connection failed: ${error instanceof Error ? error.message : String(error)}`;
      setConnection('MQTT connection failed');
      record(message, 'error');
      addEvent('system', message, 'critical');
      store.showToast(message, 'error');
    } finally {
      setBusy(null);
    }
  };

  const handleOpcUa = async () => {
    const endpoint = opcuaEndpoint.trim();
    if (!endpoint) {
      store.showToast('Enter an OPC-UA endpoint before reading.', 'error');
      return;
    }
    setBusy('opcua');
    try {
      const result = await readOpcUa(endpoint, 'ns=1;i=1001');
      const message = `OPC-UA read completed at ${endpoint}`;
      setConnection(message);
      record(message, 'success');
      addEvent('system', message, 'success');
      store.showToast(message, 'success');
      if (result !== null && result !== undefined) record(`PLC response: ${JSON.stringify(result).slice(0, 500)}`);
    } catch (error) {
      const message = `OPC-UA read failed: ${error instanceof Error ? error.message : String(error)}`;
      setConnection('OPC-UA read failed');
      record(message, 'error');
      addEvent('system', message, 'critical');
      store.showToast(message, 'error');
    } finally {
      setBusy(null);
    }
  };

  return (
    <div className="flex h-full min-h-0 flex-col bg-[var(--szm-bg)] text-[var(--szm-text)]">
      <header className="szm-panel-header flex-shrink-0">
        <Globe size={14} className="text-[var(--szm-info)]" />
        <span className="szm-panel-title">FLEET COMMAND</span>
        <span className="ml-auto flex items-center gap-1.5 font-mono text-[10px] text-[var(--szm-text-muted)]"><Signal size={11} />{connection}</span>
      </header>

      <div className="flex min-h-0 flex-1 flex-col lg:flex-row">
        <section className="flex min-h-0 flex-1 items-center justify-center p-6">
          <div className="max-w-md border border-dashed border-[var(--szm-border-strong)] p-8 text-center">
            <Wifi size={26} className="mx-auto mb-3 text-[var(--szm-text-muted)]" />
            <h1 className="m-0 text-[16px] font-semibold">No fleet telemetry connected</h1>
            <p className="mt-3 text-[11px] leading-relaxed text-[var(--szm-text-muted)]">Connect an MQTT subscriber or read a real OPC-UA endpoint. Machines, health, alerts, and remote shutdown actions are not fabricated when no source is available.</p>
            <div className="mt-5 flex items-center justify-center gap-2 font-mono text-[10px] text-[var(--szm-text-muted)]"><Cpu size={12} />LOCAL CONTROLS ONLY</div>
          </div>
        </section>

        <aside className="w-full flex-shrink-0 overflow-y-auto border-t border-[var(--szm-border)] bg-[var(--szm-panel)] lg:w-[340px] lg:border-l lg:border-t-0" aria-label="Fleet uplink controls">
          <section className="border-b border-[var(--szm-border)] p-4">
            <h2 className="m-0 flex items-center gap-2 text-[12px] font-semibold"><Wifi size={14} className="text-[var(--szm-success)]" />MQTT subscriber</h2>
            <label htmlFor="mqttBroker" className="mt-3 block text-[11px] text-[var(--szm-text-muted)]">Broker host and port</label>
            <input id="mqttBroker" value={mqttBroker} onChange={event => setMqttBroker(event.target.value)} placeholder="broker.example:1883" className="mt-1 h-8 w-full border border-[var(--szm-border)] bg-[var(--szm-surface-raised)] px-2 font-mono text-[11px]" />
            <ToolButton label={busy === 'mqtt' ? 'Connecting…' : 'Start uplink'} icon={<Wifi size={13} />} variant="primary" className="mt-3 w-full" disabled={busy !== null} onClick={() => void handleMqtt()} />
          </section>

          <section className="border-b border-[var(--szm-border)] p-4">
            <h2 className="m-0 flex items-center gap-2 text-[12px] font-semibold"><Globe size={14} className="text-[var(--szm-info)]" />OPC-UA reader</h2>
            <label htmlFor="opcuaEndpoint" className="mt-3 block text-[11px] text-[var(--szm-text-muted)]">Endpoint</label>
            <input id="opcuaEndpoint" value={opcuaEndpoint} onChange={event => setOpcuaEndpoint(event.target.value)} placeholder="opc.tcp://host:4840" className="mt-1 h-8 w-full border border-[var(--szm-border)] bg-[var(--szm-surface-raised)] px-2 font-mono text-[11px]" />
            <ToolButton label={busy === 'opcua' ? 'Reading…' : 'Read PLC'} icon={<Activity size={13} />} className="mt-3 w-full" disabled={busy !== null} onClick={() => void handleOpcUa()} />
          </section>

          <section className="p-4" aria-label="Connection log">
            <h2 className="m-0 text-[12px] font-semibold">Connection log</h2>
            {log.length === 0 ? <p className="mt-3 text-[11px] leading-relaxed text-[var(--szm-text-muted)]">No connection attempts yet.</p> : <div className="mt-3 space-y-2">{log.map(entry => <div key={entry.id} className="border-b border-[var(--szm-border)] pb-2 text-[10px]"><div className="flex items-center gap-1 font-mono text-[var(--szm-text-muted)]">{entry.tone === 'success' ? <CheckCircle size={11} /> : entry.tone === 'error' ? <XCircle size={11} /> : <AlertTriangle size={11} />}{entry.time}</div><p className="mt-1 break-words leading-relaxed">{entry.message}</p></div>)}</div>}
          </section>
        </aside>
      </div>
    </div>
  );
};
