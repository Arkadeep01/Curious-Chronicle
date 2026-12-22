import { useEffect, useState } from "react";
import AILoadingState from "./AILoadingState";
import AIErrorState from "./AIErrorState";
import AIImagePreview from "./AIImagePreview";
import { generateImageJob, getImageJob, acceptGeneratedImage, deleteGeneratedImage, normalizeAIRequestError } from "../../services/aiService";

const STYLES = [
  ["photorealistic","Photorealistic"],["editorial","Editorial"],["digital_illustration","Digital illustration"],["minimalist","Minimalist"],["cinematic","Cinematic"],["abstract","Abstract"],["flat_illustration","Flat illustration"],["watercolor","Watercolor"],["concept_art","Concept art"]
];
const RATIOS = ["16:9","4:3","1:1","3:2","9:16"];

export default function AIImageGenerator({ title = "", category = "", getContent, postId = null, onUseImage, isOpen, onClose }) {
  const [prompt, setPrompt] = useState("");
  const [style, setStyle] = useState("editorial");
  const [aspectRatio, setAspectRatio] = useState("16:9");
  const [count, setCount] = useState(1);
  const [job, setJob] = useState(null);
  const [images, setImages] = useState([]);
  const [selectedId, setSelectedId] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [notice, setNotice] = useState("");

  useEffect(() => {
    if (!job?.job_id) return;
    if (!['queued','running'].includes(job.status)) return;
    const t = setInterval(async () => {
      try {
        const next = await getImageJob(job.job_id);
        setJob(next);
        setImages(next.images || []);
        if (!['queued','running'].includes(next.status)) clearInterval(t);
      } catch (e) {
        setError(normalizeAIRequestError(e));
        clearInterval(t);
      }
    }, 2000);
    return () => clearInterval(t);
  }, [job?.job_id, job?.status]);

  const buildPayload = () => {
    const summary = typeof getContent === 'function' ? String(getContent() || '').slice(0, 1000) : '';
    return {
      prompt: prompt.trim(),
      title: title || '',
      category: category || '',
      content_summary: summary,
      style,
      aspect_ratio: aspectRatio,
      image_count: Number(count) || 1,
      post_id: postId || undefined,
    };
  };

  const run = async () => {
    setLoading(true); setError(null); setNotice(""); setImages([]); setSelectedId(null);
    try {
      const res = await generateImageJob(buildPayload());
      setJob(res);
      setImages(res.images || []);
      if (res.status === 'succeeded') setNotice('Images generated. Choose one to use as your cover.');
      else setNotice('Image generation started. This may take a moment.');
    } catch (e) {
      setError(normalizeAIRequestError(e));
    } finally {
      setLoading(false);
    }
  };

  const handleAccept = async (img) => {
    setError(null);
    try {
      await acceptGeneratedImage(img.id);
      setSelectedId(img.id);
      onUseImage?.(img);
      setNotice('AI image selected as cover. Save/publish when ready.');
    } catch (e) { setError(normalizeAIRequestError(e)); }
  };

  const handleDelete = async (img) => {
    setError(null);
    try {
      await deleteGeneratedImage(img.id);
      setImages((prev) => prev.filter((x) => x.id !== img.id));
      if (selectedId === img.id) setSelectedId(null);
    } catch (e) { setError(normalizeAIRequestError(e)); }
  };

  if (!isOpen) return null;
  return (
    <aside className="ai-writing-panel" aria-label="AI image generator">
      <div className="ai-title-panel-header">
        <div>
          <h2>AI image generator</h2>
          <p>Generate a blog cover image, preview it, then use it only if you approve.</p>
        </div>
        <button type="button" className="ai-btn ai-btn-ghost" onClick={onClose}>Close</button>
      </div>

      <div className="ai-title-form">
        <label className="ai-field ai-field-full">
          <span className="ai-field-label">Image prompt</span>
          <textarea className="ai-input ai-textarea" rows={3} value={prompt} maxLength={1000} onChange={(e)=>setPrompt(e.target.value)} placeholder="Describe the cover image you want..." />
        </label>
        <label className="ai-field"><span className="ai-field-label">Style</span>
          <select className="ai-input" value={style} onChange={(e)=>setStyle(e.target.value)}>{STYLES.map(([v,l])=><option key={v} value={v}>{l}</option>)}</select>
        </label>
        <label className="ai-field"><span className="ai-field-label">Aspect ratio</span>
          <select className="ai-input" value={aspectRatio} onChange={(e)=>setAspectRatio(e.target.value)}>{RATIOS.map((r)=><option key={r} value={r}>{r}</option>)}</select>
        </label>
        <label className="ai-field"><span className="ai-field-label">Images</span>
          <select className="ai-input" value={count} onChange={(e)=>setCount(e.target.value)}>{[1,2,3,4].map((n)=><option key={n} value={n}>{n}</option>)}</select>
        </label>
        <div className="ai-form-actions">
          <button type="button" className="ai-btn ai-btn-primary" onClick={run} disabled={loading}>{loading ? 'Generating...' : 'Generate image'}</button>
          <button type="button" className="ai-btn ai-btn-secondary" onClick={() => { setPrompt(''); setNotice('Using blog context as prompt.'); run(); }} disabled={loading}>Generate from blog context</button>
        </div>
      </div>
      <div className="ai-title-output">
        {(loading || ['queued','running'].includes(job?.status)) ? <AILoadingState label="Generating image..." /> : null}
        {!loading && error ? <AIErrorState error={error} onRetry={run} /> : null}
        {notice ? <p className="ai-status-note">{notice}</p> : null}
        <AIImagePreview images={images} selectedId={selectedId} onSelect={(img)=>setSelectedId(img.id)} onAccept={handleAccept} onDelete={handleDelete} busy={loading} />
      </div>
    </aside>
  );
}
