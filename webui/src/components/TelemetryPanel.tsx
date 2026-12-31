import { useState, useEffect } from 'react';
import { useTelemetryAPI, TelemetryDataPoint } from '../hooks/useTelemetryAPI';

interface TelemetryPanelProps {
  streamId?: string;
}

export default function TelemetryPanel({ streamId }: TelemetryPanelProps) {
  const { queryData, getStreamStatus } = useTelemetryAPI();
  const [liveData, setLiveData] = useState<TelemetryDataPoint[]>([]);
  const [streamStatus, setStreamStatus] = useState<any>(null);

  useEffect(() => {
    if (!streamId) {
      setLiveData([]);
      setStreamStatus(null);
      return;
    }

    let cancelled = false;
    const fetchData = async () => {
      const result = await queryData(streamId, { timeWindowSeconds: 300 });
      if (cancelled) return;
      setLiveData(result?.dataPoints ?? []);

      const status = await getStreamStatus(streamId);
      if (!cancelled) setStreamStatus(status ?? null);
    };

    fetchData();
    const interval = setInterval(fetchData, 2000);
    return () => {
      cancelled = true;
      clearInterval(interval);
    };
  }, [streamId, queryData, getStreamStatus]);

  const sensorDataMap = new Map<string, TelemetryDataPoint[]>();
  liveData.forEach(point => {
    if (!sensorDataMap.has(point.sensor_type)) sensorDataMap.set(point.sensor_type, []);
    sensorDataMap.get(point.sensor_type)!.push(point);
  });

  const displaySensors = Array.from(sensorDataMap.keys()).map(sensorType => {
    const data = sensorDataMap.get(sensorType)!;
    const latestValue = data[data.length - 1]?.value ?? 0;
    const values = data.map(p => p.value);
    return {
      id: `live-${sensorType}`,
      name: sensorType,
      value: latestValue,
      unit: '',
      min: Math.min(...values),
      max: Math.max(...values),
      status: 'normal' as const,
      history: data.map(p => ({ time: p.timestamp * 1000, value: p.value })),
    };
  });

  const hasStream = Boolean(streamId);
  const hasData = displaySensors.length > 0;

  return (
    <div className="h-full flex flex-col bg-forge-surface overflow-hidden">
      <div className="px-3 py-2 border-b border-forge-border flex items-center justify-between">
        <div className="flex items-center gap-2">
          <div className={`w-1.5 h-1.5 rounded-full ${hasStream && hasData ? 'bg-forge-green' : 'bg-forge-yellow'}`} />
          <span className="text-[10px] font-bold text-forge-text tracking-wider">
            {hasStream && hasData ? 'LIVE TELEMETRY' : 'TELEMETRY UNAVAILABLE'}
          </span>
        </div>
        <span className="text-[8px] text-forge-text-muted font-mono">
          {displaySensors.length} CHANNELS
          {streamStatus && ` • ${streamStatus.data_points} DATA POINTS`}
        </span>
      </div>

      {hasStream && (
        <div className="px-3 py-1.5 bg-forge-accent/10 border-b border-forge-accent/20">
          <p className="text-[8px] text-forge-accent-muted font-mono">Stream: {streamId}</p>
        </div>
      )}

      <div className="flex-1 overflow-y-auto p-2 space-y-1.5">
        {!hasData && (
          <p className="p-3 text-[9px] leading-relaxed text-forge-text-muted" role="status">
            {hasStream
              ? 'No telemetry samples were returned for this stream. No values or statuses were inferred.'
              : 'No telemetry stream is connected. Demo and randomly generated sensor channels are disabled.'}
          </p>
        )}
        {displaySensors.map(sensor => <SensorCard key={sensor.id} sensor={sensor} />)}
      </div>
    </div>
  );
}

function SensorCard({ sensor }: { sensor: {
  id: string;
  name: string;
  value: number;
  unit: string;
  min: number;
  max: number;
  status: 'normal' | 'warning' | 'critical';
  history: { time: number; value: number }[];
} }) {
  const range = sensor.max - sensor.min || 1;
  const ratio = sensor.max === 0 ? 0 : sensor.value / sensor.max;
  const sparklinePoints = sensor.history.map((p, i) => {
    const x = sensor.history.length <= 1 ? 50 : (i / (sensor.history.length - 1)) * 100;
    const y = 100 - ((p.value - sensor.min) / range) * 100;
    return `${x},${y}`;
  }).join(' ');
  const statusColor = sensor.status === 'critical' ? '#ff3344' :
    sensor.status === 'warning' ? '#ffaa00' : '#00ff88';

  return (
    <div className="glass-panel rounded-lg p-2.5">
      <div className="flex items-center justify-between mb-1.5">
        <span className="text-[9px] font-medium text-forge-text-dim uppercase tracking-wider">{sensor.name}</span>
        <span className="text-[8px] font-bold tracking-wider text-forge-green">{sensor.status.toUpperCase()}</span>
      </div>
      <div className="flex items-end justify-between mb-2">
        <div className="flex items-baseline gap-1">
          <span className="text-lg font-bold text-forge-text font-mono tabular-nums">{sensor.value.toFixed(1)}</span>
          <span className="text-[9px] text-forge-text-muted">{sensor.unit}</span>
        </div>
        <span className="text-[8px] text-forge-text-muted">MAX: {sensor.max} {sensor.unit}</span>
      </div>
      <div className="h-1 bg-forge-panel rounded-full overflow-hidden mb-2">
        <div className="h-full rounded-full" style={{ width: `${Math.max(0, Math.min(100, ratio * 100))}%`, background: statusColor }} />
      </div>
      <svg viewBox="0 0 100 100" preserveAspectRatio="none" className="h-8 w-full">
        <polyline points={sparklinePoints} fill="none" stroke={statusColor} strokeWidth="1.5" vectorEffect="non-scaling-stroke" />
      </svg>
    </div>
  );
}
