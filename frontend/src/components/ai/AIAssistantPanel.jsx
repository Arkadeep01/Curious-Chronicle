import { useEffect, useState } from 'react';
import AITitleGenerator from './AITitleGenerator';
import AIWritingAssistant from './AIWritingAssistant';
import AIUsageIndicator from './AIUsageIndicator';
import apiInstance from '../../utils/axios';

const TABS = [
  { id: 'title', label: 'Title', feature: 'title' },
  { id: 'writing', label: 'Writing', feature: 'writing' },
];

export default function AIAssistantPanel({
  open, onClose, tab = 'title', onTabChange,
  title, category, keywords, getContent, onUseTitle,
  editorRef, writingSelection, writingAction,
}) {
  const [localTab, setLocalTab] = useState(tab);
  const [caps, setCaps] = useState(null);
  const activeTab = onTabChange ? tab : localTab;
  const setTab = onTabChange || setLocalTab;

  useEffect(() => {
    if (!open) return;
    let active = true;
    apiInstance.get('/api/ai/capabilities/').then((res)=>{ if(active) setCaps(res.data); }).catch(()=>{ if(active) setCaps(null); });
    return () => { active = false; };
  }, [open]);

  useEffect(() => {
    if (!open) return;
    const onKey = (e) => { if (e.key === 'Escape') onClose?.(); };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [open, onClose]);

  useEffect(() => {
    if (!open) return undefined;
    const previous = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    return () => { document.body.style.overflow = previous; };
  }, [open]);

  if (!open) return null;
  const enabled = (id) => {
    const t = TABS.find(x=>x.id===id);
    if (!caps?.features || !t?.feature) return true;
    return caps.features[t.feature] !== false;
  };

  return (
    <div className="ai-assistant-drawer-backdrop" role="presentation" onMouseDown={(e)=>{ if(e.target===e.currentTarget) onClose?.(); }}>
      <aside className="ai-assistant-panel ai-assistant-drawer" role="dialog" aria-modal="true" aria-label="AI writing assistant">
        <div className="ai-assistant-header">
          <div>
            <h2>AI Assistant</h2>
            <p>Generate titles or refine writing. Nothing is applied until you approve.</p>
          </div>
          <div className="ai-assistant-header-actions">
            <AIUsageIndicator />
            <button type="button" className="ai-btn ai-btn-ghost" onClick={onClose}>Close</button>
          </div>
        </div>
        <div className="ai-assistant-tabs" role="tablist" aria-label="AI assistant sections">
          {TABS.map((t) => (
            <button key={t.id} role="tab" aria-selected={activeTab===t.id} aria-disabled={!enabled(t.id)} disabled={!enabled(t.id)} className={`ai-assistant-tab ${activeTab===t.id ? 'is-active' : ''}`} onClick={() => setTab(t.id)} type="button">{t.label}</button>
          ))}
        </div>
        <div className="ai-assistant-body">
          {activeTab === 'title' && enabled('title') && (
            <AITitleGenerator embedded={true} existingTitle={title} getContent={getContent} category={category} keywords={keywords} onUseTitle={onUseTitle} />
          )}
          {activeTab === 'writing' && enabled('writing') && (
            <AIWritingAssistant editorRef={editorRef} title={title} category={category} isOpen={true} onClose={onClose} initialAction={writingAction || 'phrase'} initialSelection={writingSelection || null} />
          )}
          {!enabled(activeTab) && <p className="ai-status-note">This AI feature is currently unavailable.</p>}
        </div>
      </aside>
    </div>
  );
}
