import React from 'react';
import { X, Copy, Check } from 'lucide-react';

export default function MCPModal({ user, onClose }) {
  const [copied, setCopied] = React.useState(false);
  const mcpUrl = `${window.location.origin}/mcp`;
  const token = localStorage.getItem('token');

  const mcpConfig = {
    mcpServers: {
      "twiggy-genie": {
        url: mcpUrl,
        headers: {
          Authorization: `Bearer ${token}`
        }
      }
    }
  };

  const inspectorCmd = `npx @modelcontextprotocol/inspector --url ${mcpUrl} --header "Authorization: Bearer ${token}"`;

  const handleCopy = (text) => {
    navigator.clipboard.writeText(text);
    setCopied(text === token ? 'token' : (text === mcpUrl ? 'url' : 'inspector'));
    setTimeout(() => setCopied(false), 2000);
  };

  return (
    <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50 p-4">
      <div className="bg-white rounded-2xl w-full max-w-2xl shadow-2xl overflow-hidden animate-in zoom-in-95 duration-200">
        <div className="flex items-center justify-between p-6 border-b bg-gray-50/50">
          <div>
            <h2 className="text-xl font-bold flex items-center gap-2">
              <Cpu className="text-twiggy-orange" /> MCP Connection
            </h2>
            <p className="text-xs text-gray-500 mt-1">Connect Twiggy Genie tools to MCP Clients & Inspectors</p>
          </div>
          <button onClick={onClose} className="p-2 hover:bg-gray-200 rounded-full transition-colors"><X size={20} /></button>
        </div>
        
        <div className="p-8 space-y-8 overflow-y-auto max-h-[70vh] custom-scrollbar">
          {/* Quick Inspector */}
          <div className="space-y-3">
            <label className="text-[10px] font-black text-gray-400 uppercase tracking-widest flex justify-between items-center">
              <span>Step 1: Test with MCP Inspector</span>
              <button 
                onClick={() => handleCopy(inspectorCmd)} 
                className="text-twiggy-orange hover:bg-orange-50 px-2 py-1 rounded flex items-center gap-1 transition-colors"
              >
                {copied === 'inspector' ? <Check size={12} /> : <Copy size={12} />} 
                {copied === 'inspector' ? 'COPIED' : 'COPY COMMAND'}
              </button>
            </label>
            <div className="bg-gray-900 rounded-xl p-4 font-mono text-xs text-emerald-400 break-all leading-relaxed shadow-inner">
              <span className="text-gray-500 mr-2">$</span>
              {inspectorCmd}
            </div>
            <p className="text-[10px] text-gray-500 italic text-center">Run this in your terminal to see live tools & guardrails!</p>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            <div className="space-y-2">
              <label className="text-[10px] font-black text-gray-400 uppercase tracking-widest flex justify-between">
                <span>Endpoint URL</span>
                <button onClick={() => handleCopy(mcpUrl)} className="text-twiggy-orange hover:underline">
                  {copied === 'url' ? 'Copied' : 'Copy'}
                </button>
              </label>
              <code className="block bg-gray-50 border p-3 rounded-lg text-xs break-all font-mono text-gray-700">
                {mcpUrl}
              </code>
            </div>

            <div className="space-y-2">
              <label className="text-[10px] font-black text-gray-400 uppercase tracking-widest flex justify-between">
                <span>Bearer Token</span>
                <button onClick={() => handleCopy(token)} className="text-twiggy-orange hover:underline">
                  {copied === 'token' ? 'Copied' : 'Copy'}
                </button>
              </label>
              <code className="block bg-gray-50 border p-3 rounded-lg text-xs break-all font-mono text-gray-700 line-clamp-1">
                {token}
              </code>
            </div>
          </div>

          <div className="space-y-3">
            <label className="text-[10px] font-black text-gray-400 uppercase tracking-widest">Streamable HTTP Config (JSON)</label>
            <pre className="block bg-twiggy-dark text-gray-300 p-5 rounded-xl text-[10px] overflow-x-auto font-mono leading-relaxed shadow-lg">
              {JSON.stringify(mcpConfig, null, 2)}
            </pre>
          </div>

          <div className="bg-amber-50 border border-amber-100 p-4 rounded-xl text-xs text-amber-700 flex gap-3">
            <div className="text-xl mt-0.5">⚠️</div>
            <div>
              <p className="font-bold mb-1">Session Security</p>
              This token is personal. Do not share it. It will expire when you logout or after a few hours of inactivity.
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

import { Cpu } from 'lucide-react';
