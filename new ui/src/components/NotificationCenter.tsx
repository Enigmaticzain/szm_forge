import React, { useMemo, useState } from 'react';
import { Bell, AlertTriangle, CheckCircle, Info, XCircle, X, Clock, Trash2, Eye } from 'lucide-react';
import { useSessionEvents, type SessionEventSeverity } from '../store/SessionEventContext';

interface Props {
  isOpen: boolean;
  onClose: () => void;
}

const typeConfig = {
  info: { icon: <Info size={14} />, color: 'text-[var(--szm-info)]' },
  success: { icon: <CheckCircle size={14} />, color: 'text-[var(--szm-success)]' },
  warning: { icon: <AlertTriangle size={14} />, color: 'text-[var(--szm-warning)]' },
  critical: { icon: <XCircle size={14} />, color: 'text-[var(--szm-danger)]' },
};

export const NotificationCenter: React.FC<Props> = ({ isOpen, onClose }) => {
  const { events } = useSessionEvents();
  const [filter, setFilter] = useState<'all' | 'unread' | 'critical'>('all');
  const [readIds, setReadIds] = useState<Set<string>>(() => new Set());
  const [clearedIds, setClearedIds] = useState<Set<string>>(() => new Set());

  const notifications = useMemo(() => events
    .filter(event => !clearedIds.has(event.id))
    .map(event => ({
      id: event.id,
      type: event.severity as SessionEventSeverity,
      title: event.title,
      timestamp: event.time,
      read: readIds.has(event.id),
      source: event.type,
    })), [events, clearedIds, readIds]);

  if (!isOpen) return null;

  const unreadCount = notifications.filter(notification => !notification.read).length;
  const criticalCount = notifications.filter(notification => notification.type === 'critical').length;
  const filtered = notifications.filter(notification => {
    if (filter === 'unread') return !notification.read;
    if (filter === 'critical') return notification.type === 'critical';
    return true;
  });

  const toggleRead = (id: string) => {
    setReadIds(previous => {
      const next = new Set(previous);
      if (next.has(id)) next.delete(id); else next.add(id);
      return next;
    });
  };

  return (
    <div className="fixed inset-0 z-[100] flex justify-end" role="dialog" aria-modal="true" aria-label="Notifications">
      <button type="button" aria-label="Close notifications" className="absolute inset-0 cursor-default bg-black/45" onClick={onClose} />
      <section className="relative flex h-full w-[min(420px,100vw)] flex-col border-l border-[var(--szm-border)] bg-[var(--szm-panel)]">
        <header className="flex min-h-12 items-center justify-between border-b border-[var(--szm-border)] px-4">
          <div className="flex items-center gap-2">
            <Bell size={16} className="text-[var(--szm-accent)]" />
            <h2 className="m-0 text-[12px] font-semibold text-[var(--szm-text)]">Notifications</h2>
            {unreadCount > 0 && <span className="bg-[var(--szm-accent-soft)] px-1.5 py-0.5 font-mono text-[10px] text-[var(--szm-accent)]">{unreadCount}</span>}
          </div>
          <button type="button" aria-label="Close notifications" className="p-1.5 text-[var(--szm-text-muted)] hover:text-[var(--szm-text)]" onClick={onClose}><X size={16} /></button>
        </header>

        <div className="flex items-center gap-1 border-b border-[var(--szm-border)] px-3 py-2">
          {[
            { id: 'all', label: 'All', count: notifications.length },
            { id: 'unread', label: 'Unread', count: unreadCount },
            { id: 'critical', label: 'Critical', count: criticalCount },
          ].map(item => (
            <button key={item.id} type="button" onClick={() => setFilter(item.id as typeof filter)} className={`min-h-7 border px-2 text-[11px] ${filter === item.id ? 'border-[var(--szm-accent)] bg-[var(--szm-accent-soft)] text-[var(--szm-accent)]' : 'border-transparent text-[var(--szm-text-muted)] hover:text-[var(--szm-text)]'}`}>
              {item.label} ({item.count})
            </button>
          ))}
          <div className="ml-auto flex items-center gap-1">
            <button type="button" aria-label="Mark all notifications read" title="Mark all read" disabled={unreadCount === 0} className="p-1.5 text-[var(--szm-text-muted)] hover:text-[var(--szm-text)] disabled:opacity-40" onClick={() => setReadIds(new Set(notifications.map(notification => notification.id)))}><Eye size={13} /></button>
            <button type="button" aria-label="Clear all notifications" title="Clear all" disabled={notifications.length === 0} className="p-1.5 text-[var(--szm-text-muted)] hover:text-[var(--szm-danger)] disabled:opacity-40" onClick={() => setClearedIds(new Set(notifications.map(notification => notification.id)))}><Trash2 size={13} /></button>
          </div>
        </div>

        <div className="min-h-0 flex-1 overflow-y-auto">
          {filtered.length === 0 ? (
            <div className="flex h-full flex-col items-center justify-center p-6 text-center text-[var(--szm-text-muted)]">
              <Bell size={24} className="mb-2 opacity-60" />
              <span className="text-[12px]">{notifications.length === 0 ? 'No session notifications' : 'No notifications in this view'}</span>
              <span className="mt-1 max-w-64 text-[11px] leading-relaxed">Imports, geometry generation, exports and analyses appear here as they happen.</span>
            </div>
          ) : (
            <div className="space-y-1 p-2">
              {filtered.map(notification => {
                const config = typeConfig[notification.type];
                return (
                  <button key={notification.id} type="button" aria-pressed={notification.read} onClick={() => toggleRead(notification.id)} className={`w-full border p-3 text-left transition-colors ${notification.read ? 'border-[var(--szm-border)] bg-[var(--szm-surface)]' : 'border-[var(--szm-border-strong)] bg-[var(--szm-surface-raised)] hover:border-[var(--szm-accent)]'}`}>
                    <div className="flex items-start gap-2.5">
                      <span className={`mt-0.5 flex-shrink-0 ${config.color}`}>{config.icon}</span>
                      <span className="min-w-0 flex-1">
                        <span className="flex items-start justify-between gap-2">
                          <span className={`text-[11px] font-semibold leading-snug ${notification.read ? 'text-[var(--szm-text-dim)]' : 'text-[var(--szm-text)]'}`}>{notification.title}</span>
                          {!notification.read && <span className="szm-status-dot mt-1 flex-shrink-0" data-tone="info" title="Unread" />}
                        </span>
                        <span className="mt-2 flex items-center gap-3 text-[10px] text-[var(--szm-text-muted)]">
                          <span className="flex items-center gap-1"><Clock size={11} />{notification.timestamp}</span>
                          <span className="capitalize">{notification.source}</span>
                          <span className="ml-auto">{notification.read ? 'Read' : 'Unread'}</span>
                        </span>
                      </span>
                    </div>
                  </button>
                );
              })}
            </div>
          )}
        </div>
        <footer className="border-t border-[var(--szm-border)] px-4 py-2 text-[10px] text-[var(--szm-text-muted)]">{notifications.length} session event{notifications.length === 1 ? '' : 's'} · select an event to toggle read state</footer>
      </section>
    </div>
  );
};
