import { useState, useRef, useEffect } from 'react';
import { Volume2, Pause, Play, Square, Loader2 } from 'lucide-react';
import toast from 'react-hot-toast';
import api from '../api/axios';
import { useLanguage } from '../context/useLanguage';

/**
 * Sarvam AI Regional Text-to-Speech Audio Player Button.
 * Supports Play, Pause/Resume, Stop, frontend audio blob caching per text+language,
 * and honest error alerts when backend SARVAM_API_KEY is unavailable.
 */
function SpeakAdvisoryButton({ text, label }) {
  const { language, t } = useLanguage();
  const [status, setStatus] = useState('idle'); // 'idle' | 'loading' | 'playing' | 'paused'
  const [errorMsg, setErrorMsg] = useState('');
  const audioRef = useRef(null);
  const blobUrlCacheRef = useRef(new Map());

  const cleanupAudio = () => {
    if (audioRef.current) {
      audioRef.current.pause();
      audioRef.current.src = '';
      audioRef.current = null;
    }
  };

  useEffect(() => {
    const cache = blobUrlCacheRef.current;
    return () => {
      cleanupAudio();
      cache.forEach((url) => URL.revokeObjectURL(url));
      cache.clear();
    };
  }, []);

  // Reset active playback if spoken text or language changes
  useEffect(() => {
    cleanupAudio();
    Promise.resolve().then(() => {
      setStatus('idle');
      setErrorMsg('');
    });
  }, [text, language]);

  const playBlobUrl = (url) => {
    cleanupAudio();
    const audio = new Audio(url);
    audioRef.current = audio;
    audio.onended = () => setStatus('idle');
    audio.onerror = () => {
      setStatus('idle');
      setErrorMsg(t('tts_playback_error'));
    };
    audio
      .play()
      .then(() => setStatus('playing'))
      .catch(() => {
        setStatus('idle');
        setErrorMsg(t('tts_playback_error'));
      });
  };

  const handlePlay = async () => {
    if (!text || !text.trim()) return;
    if (status === 'paused' && audioRef.current) {
      audioRef.current.play();
      setStatus('playing');
      return;
    }

    const cacheKey = `${language}:${text}`;
    const existingUrl = blobUrlCacheRef.current.get(cacheKey);
    if (existingUrl) {
      setErrorMsg('');
      playBlobUrl(existingUrl);
      return;
    }

    setStatus('loading');
    setErrorMsg('');
    try {
      const res = await api.post(
        '/api/advisory/tts',
        { text, language },
        { responseType: 'blob' }
      );
      const url = URL.createObjectURL(res.data);
      blobUrlCacheRef.current.set(cacheKey, url);
      playBlobUrl(url);
    } catch (err) {
      setStatus('idle');
      let detail = t('tts_unavailable');
      if (err.response?.data instanceof Blob) {
        try {
          const txt = await err.response.data.text();
          const parsed = JSON.parse(txt);
          if (parsed?.detail) detail = parsed.detail;
        } catch {
          // keep fallback message
        }
      } else if (err.response?.data?.detail) {
        detail = err.response.data.detail;
      }
      setErrorMsg(detail);
      toast.error(detail);
    }
  };

  const handlePause = () => {
    if (audioRef.current && status === 'playing') {
      audioRef.current.pause();
      setStatus('paused');
    }
  };

  const handleStop = () => {
    cleanupAudio();
    setStatus('idle');
  };

  return (
    <div style={{ display: 'inline-flex', flexDirection: 'column', gap: 4 }}>
      <div style={{ display: 'inline-flex', alignItems: 'center', gap: 6, flexWrap: 'wrap' }}>
        {status === 'playing' ? (
          <button type="button" className="secondary-btn" onClick={handlePause}>
            <Pause size={15} /> {t('tts_pause')}
          </button>
        ) : (
          <button
            type="button"
            className="secondary-btn"
            onClick={handlePlay}
            disabled={status === 'loading' || !text?.trim()}
          >
            {status === 'loading' ? (
              <Loader2 size={15} className="spin" />
            ) : status === 'paused' ? (
              <Play size={15} />
            ) : (
              <Volume2 size={15} />
            )}
            <span>
              {status === 'loading'
                ? t('tts_generating')
                : status === 'paused'
                ? t('tts_resume')
                : label || t('tts_listen')}
            </span>
          </button>
        )}

        {(status === 'playing' || status === 'paused') && (
          <button
            type="button"
            className="secondary-btn"
            onClick={handleStop}
            aria-label={t('tts_stop')}
          >
            <Square size={14} /> {t('tts_stop')}
          </button>
        )}
      </div>

      {errorMsg && (
        <span style={{ fontSize: 11.5, color: '#b91c1c' }} role="alert">
          {errorMsg}
        </span>
      )}
    </div>
  );
}

export default SpeakAdvisoryButton;
