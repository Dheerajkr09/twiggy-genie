import React, { useState, useRef, useEffect } from 'react';
import { Send, Bot, User, ChevronDown, ChevronUp, AlertCircle, CheckCircle2, RotateCcw, CloudRain, Sun, Cloud, Thermometer, Mic, MicOff, Volume2, VolumeX } from 'lucide-react';
import { chatStream, getChatHistory, getContextSuggestion } from '../api';

export default function Chat({ user, sessionId, onCartUpdate, onOrderUpdate }) {
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [context, setContext] = useState(null);
  const [isListening, setIsListening] = useState(false);
  const [speechSupported, setSpeechSupported] = useState(false);
  const [speakEnabled, setSpeakEnabled] = useState(false);
  const speakEnabledRef = useRef(false);
  const scrollRef = useRef(null);
  const recognitionRef = useRef(null);

  useEffect(() => {
    speakEnabledRef.current = speakEnabled;
  }, [speakEnabled]);

  useEffect(() => {
    initSpeech();
  }, []);

  useEffect(() => {
    loadContext();
  }, [user?.city, user?.lat, user?.lng, user?.diet, user?.default_budget]);

  const budgetLimit = user?.default_budget || 300;
  const activeSuggestions = [
    `Spicy veg under ₹${budgetLimit} in 30 mins`,
    "Light Jain lunch",
    `Kuch teekha veg ${budgetLimit} ke andar bhejo`,
    "Do plate kar do",
    "Mera usual manga do",
    "Make it two",
    "Order my usual"
  ];

  const loadContext = async () => {
    try {
      const data = await getContextSuggestion();
      setContext(data);
    } catch (err) {
      console.error("Context load error", err);
    }
  };

  const initSpeech = () => {
    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (SpeechRecognition) {
      setSpeechSupported(true);
      const rec = new SpeechRecognition();
      rec.continuous = false;
      rec.interimResults = false;
      rec.lang = 'en-IN';
      rec.onresult = (e) => {
        const text = e.results[0][0].transcript;
        setInput(text);
        setIsListening(false);
      };
      rec.onerror = () => setIsListening(false);
      rec.onend = () => setIsListening(false);
      recognitionRef.current = rec;
    }
  };

  const toggleListening = () => {
    if (!recognitionRef.current) return;
    if (isListening) {
      recognitionRef.current.stop();
    } else {
      setIsListening(true);
      recognitionRef.current.start();
    }
  };

  const speakReply = (text) => {
    if (!speakEnabledRef.current || !window.speechSynthesis || !text) return;
    window.speechSynthesis.cancel();
    const cleanText = text.replace(/\*\*|`|#|_/g, '');
    const utterance = new SpeechSynthesisUtterance(cleanText);
    utterance.lang = 'en-IN';
    window.speechSynthesis.speak(utterance);
  };

  useEffect(() => {
    if (sessionId) {
      loadHistory();
    } else {
      setMessages([
        { role: 'assistant', text: 'Namaste! I am Twiggy Genie. How can I help you find a delicious meal today?' }
      ]);
    }
  }, [sessionId]);

  const loadHistory = async () => {
    try {
      const history = await getChatHistory(sessionId);
      if (history.length > 0) {
        const filtered = history.filter(h => 
          (h.role === 'user' || h.role === 'assistant') && 
          (h.content || (h.tool_calls && h.tool_calls.length > 0))
        );
        const formatted = filtered.map(h => {
          let tools = [];
          if (h.tool_calls) {
            const rawTools = typeof h.tool_calls === 'string' ? JSON.parse(h.tool_calls) : (Array.isArray(h.tool_calls) ? h.tool_calls : []);
            tools = rawTools.map(tc => ({
              name: tc.name,
              args: tc.args,
              status: 'done',
              result: tc.result
            }));
          }
          return {
            role: h.role,
            text: h.content,
            tools: tools
          };
        });
        setMessages(formatted);
      } else {
        setMessages([
          { role: 'assistant', text: 'Namaste! I am Twiggy Genie. How can I help you find a delicious meal today?' }
        ]);
      }
    } catch (err) {
      console.error("History load error", err);
    }
  };

  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [messages]);

  const handleSend = async (text = input) => {
    if (!text.trim() || loading) return;

    const userMsg = { role: 'user', text };
    setMessages(prev => [...prev, userMsg]);
    setInput('');
    setLoading(true);

    let assistantMsg = { role: 'assistant', text: '', tools: [], metrics: null };
    setMessages(prev => [...prev, assistantMsg]);

    try {
      await chatStream(text, sessionId, ({ event, data }) => {
        if (event === 'token') {
          assistantMsg.text += data.text || '';
          setMessages(prev => [...prev.slice(0, -1), { ...assistantMsg }]);
        }
        else if (event === 'tool_start') {
          assistantMsg.tools.push({ name: data.tool, args: data.args, status: 'running' });
          setMessages(prev => [...prev.slice(0, -1), { ...assistantMsg }]);
        }
        else if (event === 'tool_result') {
          const idx = assistantMsg.tools.findLastIndex(t => t.name === data.tool);
          if (idx !== -1) {
            assistantMsg.tools[idx] = { 
              ...assistantMsg.tools[idx], 
              status: 'done', 
              is_error: data.is_error,
              duration: data.duration_ms,
              result: data.result
            };
          }
          setMessages(prev => [...prev.slice(0, -1), { ...assistantMsg }]);
        }
        else if (event === 'cart_updated') {
          onCartUpdate(data);
        }
        else if (event === 'order_status') {
          onOrderUpdate(data);
        }
        else if (event === 'done') {
          assistantMsg.metrics = data.usage;
          setMessages(prev => [...prev.slice(0, -1), { ...assistantMsg }]);
          setLoading(false);
          speakReply(assistantMsg.text);
        }
      });
    } catch (err) {
      assistantMsg.text += `\n\nError: ${err.message}`;
      setMessages(prev => [...prev.slice(0, -1), { ...assistantMsg }]);
      setLoading(false);
    }
  };

  const lastMsg = messages[messages.length - 1];
  const hasPlacedOrder = lastMsg?.tools?.some(t => t.name === 'place_order' && !t.is_error && t.status === 'done');
  const showPlaceOrderChip = messages.length > 0 && 
    lastMsg.role === 'assistant' && 
    !hasPlacedOrder &&
    (lastMsg.text.toLowerCase().includes('order') || 
     lastMsg.text.toLowerCase().includes('preview')) &&
    !lastMsg.text.toLowerCase().includes('placed');

  const renderMessage = (text) => {
    if (!text) return null;
    
    // Split by bold and code tags
    const parts = text.split(/(\*\*.*?\*\*|`.*?`)/g);
    
    return parts.map((part, i) => {
      if (part.startsWith('**') && part.endsWith('**')) {
        return <strong key={i} className="font-bold">{part.slice(2, -2)}</strong>;
      }
      if (part.startsWith('`') && part.endsWith('`')) {
        return <code key={i} className="bg-black/10 px-1 rounded font-mono text-[0.9em]">{part.slice(1, -1)}</code>;
      }
      return part;
    });
  };

  return (
    <div className="flex flex-col h-full bg-white relative">
      {context && (
        <div 
          onClick={() => handleSend(context.suggested_prompt)}
          className="mx-4 mt-2 p-3 bg-gradient-to-r from-twiggy-orange/10 to-orange-400/10 border border-twiggy-orange/20 rounded-xl flex items-center justify-between cursor-pointer hover:shadow-md transition-all group shrink-0"
        >
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-full bg-white flex items-center justify-center text-twiggy-orange shadow-sm">
              {context.weather === 'Rainy' ? <CloudRain size={20} /> : (context.weather === 'Clear' ? <Sun size={20} /> : <Cloud size={20} />)}
            </div>
            <div>
              <div className="text-xs font-bold text-gray-800">
                {context.greeting}! It's {context.weather} in {context.city}
                {context.temperature_c !== null && context.temperature_c !== undefined ? ` (${context.temperature_c}°C)` : ''}
              </div>
              <div className="text-[10px] text-gray-500 italic group-hover:text-twiggy-orange transition-colors">"{context.suggested_prompt}"</div>
            </div>
          </div>
          <div className="flex items-center gap-1 text-twiggy-orange font-bold text-xs">
             <Thermometer size={14} /> {context.temperature_c !== null && context.temperature_c !== undefined ? `${context.temperature_c}°C` : '--'}
          </div>
        </div>
      )}
      <div ref={scrollRef} className="flex-1 overflow-y-auto p-6 space-y-6 custom-scrollbar">
        {messages.map((m, i) => (
          <div key={i} className={`flex ${m.role === 'user' ? 'justify-end' : 'justify-start'}`}>
            <div className={`max-w-[80%] flex gap-3 ${m.role === 'user' ? 'flex-row-reverse' : ''}`}>
              <div className={`w-8 h-8 rounded-full flex items-center justify-center shrink-0 ${m.role === 'user' ? 'bg-twiggy-orange' : 'bg-gray-200'}`}>
                {m.role === 'user' ? <User size={16} className="text-white" /> : <Bot size={16} className="text-gray-600" />}
              </div>
              <div className="space-y-2">
                {m.tools && m.tools.length > 0 && (
                  <div className="space-y-1">
                    {m.tools.map((t, ti) => (
                      <ToolPill key={ti} tool={t} />
                    ))}
                  </div>
                )}
                {m.text && (
                  <div className={`p-4 rounded-2xl shadow-sm text-sm leading-relaxed whitespace-pre-wrap ${m.role === 'user' ? 'bg-twiggy-orange text-white rounded-tr-none' : 'bg-gray-100 text-gray-800 rounded-tl-none'}`}>
                    {renderMessage(m.text)}
                  </div>
                )}
                {m.metrics && (
                  <div className="text-[10px] text-gray-400 font-mono px-1 flex justify-between items-center">
                    <span>{m.metrics.model} • {(m.metrics.input_tokens || 0) + (m.metrics.output_tokens || 0)} tokens</span>
                    <span>${(m.metrics.estimated_cost_usd || 0).toFixed(4)} • {m.metrics.latency_ms}ms</span>
                  </div>
                )}
              </div>
            </div>
          </div>
        ))}
        {loading && (
          <div className="flex justify-start">
            <div className="flex gap-3 items-center text-gray-400 text-xs italic">
              <div className="w-8 h-8 rounded-full bg-gray-100 flex items-center justify-center animate-pulse">
                <Bot size={16} />
              </div>
              Genie is thinking...
            </div>
          </div>
        )}
      </div>

      <div className="p-4 border-t space-y-4 bg-gray-50/50">
        <div className="flex gap-2 overflow-x-auto pb-2 no-scrollbar">
          {showPlaceOrderChip && !loading && (
            <button 
              onClick={() => handleSend("Yes, place the order")}
              className="whitespace-nowrap px-4 py-1.5 rounded-full border-2 border-emerald-500 text-xs font-bold text-emerald-600 hover:bg-emerald-50 transition-colors bg-white shadow-sm flex items-center gap-1"
            >
              <CheckCircle2 size={14} /> Yes, Place Order
            </button>
          )}
          {activeSuggestions.map(s => (
            <button 
              key={s} onClick={() => handleSend(s)}
              className="whitespace-nowrap px-4 py-1.5 rounded-full border border-gray-200 text-xs text-gray-600 hover:border-twiggy-orange hover:text-twiggy-orange transition-colors bg-white shadow-sm"
            >
              {s}
            </button>
          ))}
        </div>
        <form onSubmit={(e) => { e.preventDefault(); handleSend(); }} className="flex gap-2">
          <button
            type="button"
            onClick={() => setSpeakEnabled(!speakEnabled)}
            className={`p-3 rounded-xl border transition-colors ${speakEnabled ? 'bg-emerald-50 border-emerald-200 text-emerald-600' : 'bg-white border-gray-200 text-gray-400'}`}
            title={speakEnabled ? "Voice Output ON" : "Voice Output OFF"}
          >
            {speakEnabled ? <Volume2 size={20} /> : <VolumeX size={20} />}
          </button>
          <div className="relative flex-1">
            <input 
              type="text" placeholder="Ask for food, restaurants, or your cart..."
              className="w-full border border-gray-200 rounded-xl pl-4 pr-12 py-3 text-sm focus:outline-none focus:ring-2 focus:ring-twiggy-orange/20 focus:border-twiggy-orange"
              value={input} onChange={e => setInput(e.target.value)}
              disabled={loading}
            />
            <button
              type="button"
              onClick={toggleListening}
              disabled={!speechSupported || loading}
              className={`absolute right-2 top-1.5 p-2 rounded-lg transition-colors ${isListening ? 'bg-red-50 text-red-500 animate-pulse' : (speechSupported ? 'text-gray-500 hover:bg-gray-100 hover:text-twiggy-orange' : 'text-gray-300 cursor-not-allowed')}`}
              title={!speechSupported ? "Voice input not supported in this browser" : (isListening ? "Stop listening" : "Voice Input (English / Hinglish)")}
            >
              {speechSupported ? <Mic size={20} /> : <MicOff size={20} />}
            </button>
          </div>
          <button 
            type="submit" disabled={loading || !input.trim()}
            className="bg-twiggy-orange text-white p-3 rounded-xl hover:bg-orange-600 disabled:opacity-50 transition-colors shadow-md"
          >
            <Send size={20} />
          </button>
        </form>
      </div>
    </div>
  );
}

function ToolPill({ tool }) {
  const [isOpen, setIsOpen] = useState(false);
  const isError = tool.is_error;
  
  return (
    <div className={`border rounded-lg overflow-hidden transition-all ${isError ? 'border-red-100 bg-red-50' : 'border-emerald-100 bg-emerald-50'}`}>
      <button 
        onClick={() => setIsOpen(!isOpen)}
        className="w-full flex items-center justify-between px-3 py-1.5 text-[10px] font-bold"
      >
        <div className="flex items-center gap-2">
          {isError ? <AlertCircle size={12} className="text-red-500" /> : <CheckCircle2 size={12} className="text-emerald-500" />}
          <span className="uppercase text-gray-700">{tool.name}</span>
          {tool.status === 'running' && <span className="animate-pulse text-gray-400 ml-1">RUNNING...</span>}
          {tool.status === 'done' && (
            <span className={`px-1.5 py-0.5 rounded text-[8px] ml-1 ${isError ? 'bg-red-500 text-white' : 'bg-emerald-500 text-white'}`}>
              {isError ? 'GUARDRAIL BLOCKED' : 'SAFE / OK'}
            </span>
          )}
        </div>
        <div className="flex items-center gap-2 text-gray-400">
          {tool.duration && <span>{tool.duration}ms</span>}
          {isOpen ? <ChevronUp size={12} /> : <ChevronDown size={12} />}
        </div>
      </button>
      {isOpen && (
        <div className="px-3 pb-2 text-[9px] font-mono text-gray-600 border-t border-white/50 pt-1 space-y-1">
          <div>
            <div className="text-gray-400 mb-1">ARGS:</div>
            <pre className="whitespace-pre-wrap bg-white/50 p-1 rounded">{JSON.stringify(tool.args, null, 2)}</pre>
          </div>
          {tool.result && (
            <div>
              <div className="text-gray-400 mb-1">RESULT:</div>
              <pre className="whitespace-pre-wrap bg-white/50 p-1 rounded max-h-32 overflow-y-auto">
                {typeof tool.result === 'string' ? tool.result : JSON.stringify(tool.result, null, 2)}
              </pre>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
