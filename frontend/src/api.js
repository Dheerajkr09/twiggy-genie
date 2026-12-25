const API_BASE = '/api';

export const apiFetch = async (endpoint, options = {}) => {
  const token = localStorage.getItem('token');
  const headers = {
    'Content-Type': 'application/json',
    ...(token && { Authorization: `Bearer ${token}` }),
    ...options.headers,
  };

  const response = await fetch(`${API_BASE}${endpoint}`, {
    ...options,
    headers,
  });

  if (response.status === 401) {
    if (!endpoint.startsWith('/auth/')) {
      localStorage.removeItem('token');
      window.location.reload();
      throw new Error('Unauthorized');
    }
  }

  if (!response.ok) {
    const error = await response.json().catch(() => ({ detail: 'Unknown error' }));
    let msg = error.detail || 'API request failed';
    if (Array.isArray(error.detail)) {
      msg = error.detail.map(e => (e.msg || '').replace(/^Value error,\s*/i, '')).join(', ');
    }
    throw new Error(msg);
  }

  return response.json();
};

export const getChatHistory = (sessionId) => apiFetch(`/chat/history?session_id=${sessionId}`);
export const getContextSuggestion = () => apiFetch('/suggestions/context', { cache: 'no-store' });

export const chatStream = async (message, sessionId, onChunk) => {
  const token = localStorage.getItem('token');
  const response = await fetch(`${API_BASE}/chat/stream`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify({ message, session_id: sessionId }),
  });

  if (!response.ok) {
    throw new Error('Chat streaming failed');
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = '';
  let currentEvent = null;

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;

    buffer += decoder.decode(value, { stream: true });
    const lines = buffer.split('\n');
    buffer = lines.pop();

    for (const line of lines) {
      const trimmed = line.trim();
      if (!trimmed) {
        currentEvent = null;
        continue;
      }
      if (trimmed.startsWith('event: ')) {
        currentEvent = trimmed.slice(7);
      } else if (trimmed.startsWith('data: ')) {
        try {
          const data = JSON.parse(trimmed.slice(6));
          onChunk({ event: currentEvent, data });
        } catch (e) {
          console.error('Error parsing SSE chunk', e);
        }
      }
    }
  }
};

export const getOrderStream = (orderId, onUpdate) => {
  const token = localStorage.getItem('token');
  const eventSource = new EventSource(`${API_BASE}/orders/${orderId}/stream?token=${token}`);
  
  const listener = (event) => {
    try {
      const data = JSON.parse(event.data);
      onUpdate(data);
      if (data.status === 'DELIVERED' || data.status === 'CANCELLED') {
        eventSource.removeEventListener('order_status', listener);
        eventSource.close();
      }
    } catch (e) {
      console.error('Error parsing order stream', e);
    }
  };

  eventSource.addEventListener('order_status', listener);

  eventSource.onerror = (err) => {
    if (eventSource.readyState !== EventSource.CLOSED) {
      console.error('Order stream error', err);
    }
    eventSource.close();
  };

  return () => {
    eventSource.removeEventListener('order_status', listener);
    eventSource.close();
  };
};
