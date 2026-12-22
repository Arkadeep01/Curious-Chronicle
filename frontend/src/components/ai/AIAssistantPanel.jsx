import { useEffect, useState } from 'react';
import AITitleGenerator from './AITitleGenerator';
import AIWritingAssistant from './AIWritingAssistant';
import AIImageGenerator from './AIImageGenerator';
import AIUsageIndicator from './AIUsageIndicator';
import apiInstance from '../../utils/axios';

const TABS = [
  { id: 'title', label: 'Title', feature: 'title' },
  { id: 'writing', label: 'Writing', feature: 'writing' },
  { id: 'image', label: 'Images', feature: 'image' },
];

export default function AIAssistantPanel({
  open, onClose, tab='title', onTabChange,
  title, category, keywords, getContent, onUseTitle,
  editorRef, writingSelection, writingAction,
  onUseImage, postId,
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

  if (!open) return null;
  const enabled = (id) => {
    const t = TABS.find(x=>x.id===id);
    if (!caps?.features || !t?.feature) return true;
    return caps.features[t.feature] !== false;
  };

  return (
    <div className="ai-assistant-panel" role="dialog" aria-modal="false" aria-label="AI blogging assistant">
      <div className="ai-assistant-header">
        <div>
          <h2>AI Assistant</h2>
          <p>Generate titles, refine writing, or create a cover image. Nothing is applied until you approve.</p>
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
        {activeTab === 'image' && enabled('image') && (
          <AIImageGenerator title={title} category={category} getContent={getContent} postId={postId} onUseImage={onUseImage} isOpen={true} onClose={onClose} />
        )}
        {!enabled(activeTab) && <p className="ai-status-note">This AI feature is currently unavailable.</p>}
      </div>
    </div>
  );
}
