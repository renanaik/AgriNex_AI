import { useEffect, useState } from 'react';
import { ImageOff } from 'lucide-react';
import api from '../api/axios';
import { useLanguage } from '../context/useLanguage';

/**
 * Loads protected backend soil images using Authorization Bearer headers
 * (never placing JWTs into query strings or browser URL history).
 * Also renders pre-signed https:// URLs directly when cloud storage is enabled.
 */
function AuthenticatedImage({
  srcPath,
  alt,
  className = '',
  style = undefined,
  onError = undefined,
  fallbackText = undefined,
}) {
  const { t } = useLanguage();
  const [objectUrl, setObjectUrl] = useState(null);
  const [failed, setFailed] = useState(false);

  const isDirectExternal = Boolean(
    srcPath && (srcPath.startsWith('https://') || srcPath.startsWith('data:'))
  );

  useEffect(() => {
    if (!srcPath || isDirectExternal) {
      return undefined;
    }

    let cancelled = false;
    let activeBlobUrl = null;

    api
      .get(srcPath, { responseType: 'blob' })
      .then((res) => {
        if (cancelled) return;
        activeBlobUrl = URL.createObjectURL(res.data);
        setObjectUrl(activeBlobUrl);
        setFailed(false);
      })
      .catch(() => {
        if (!cancelled) {
          setObjectUrl(null);
          setFailed(true);
          if (onError) onError();
        }
      });

    return () => {
      cancelled = true;
      if (activeBlobUrl) {
        URL.revokeObjectURL(activeBlobUrl);
      }
    };
  }, [srcPath, isDirectExternal, onError]);

  if (isDirectExternal) {
    return (
      <img
        src={srcPath}
        alt={alt}
        className={className}
        style={style}
        onError={onError}
      />
    );
  }

  if (failed || !srcPath) {
    return (
      <div className={`auth-img-fallback ${className}`} style={style} role="img" aria-label={alt}>
        <ImageOff size={24} />
        {(fallbackText === undefined ? t('img_unavailable') : fallbackText) && (
          <span>{fallbackText === undefined ? t('img_unavailable') : fallbackText}</span>
        )}
      </div>
    );
  }

  if (!objectUrl) {
    return (
      <div className={`auth-img-loading ${className}`} style={style} aria-busy="true">
        <div className="spinner" style={{ width: 22, height: 22 }} />
      </div>
    );
  }

  return <img src={objectUrl} alt={alt} className={className} style={style} />;
}

export default AuthenticatedImage;
