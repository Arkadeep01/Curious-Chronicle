import { useEffect, useState } from 'react';
import apiInstance from '../../utils/axios';

export default function AIUsageIndicator() {
  const [usage, setUsage] = useState(null);
  useEffect(() => {
    let active = true;
    apiInstance.get('/api/ai/usage/').then((res)=>{ if(active) setUsage(res.data); }).catch(()=>{});
    return () => { active = false; };
  }, []);
  if (!usage?.quota) return null;
  const text = usage.quota.text;
  const image = usage.quota.image;
  return <div className="ai-usage-indicator" aria-label="AI usage">Text {text?.remaining}/{text?.limit} ? Images {image?.remaining}/{image?.limit}</div>;
}
