import { useEffect, useState } from 'react';
import apiInstance from '../../utils/axios';

export default function AuthenticatedImage({ src, alt='', ...props }) {
  const [objectUrl, setObjectUrl] = useState('');
  useEffect(() => {
    let active = true;
    let url = '';
    if (!src) return undefined;
    (async () => {
      try {
        const res = await apiInstance.get(src, { responseType: 'blob' });
        if (!active) return;
        url = URL.createObjectURL(res.data);
        setObjectUrl(url);
      } catch {
        if (active) setObjectUrl('');
      }
    })();
    return () => { active = false; if (url) URL.revokeObjectURL(url); };
  }, [src]);
  if (!objectUrl) return <div className="ai-image-placeholder" aria-label="Loading image preview" />;
  return <img src={objectUrl} alt={alt} {...props} />;
}
