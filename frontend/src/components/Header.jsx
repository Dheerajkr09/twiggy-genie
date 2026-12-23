import React, { useState } from 'react';
import ProfileModal from './ProfileModal';
import MCPModal from './MCPModal';
import PastOrdersModal from './PastOrdersModal';
import { LogOut, User, Cpu, ClipboardList, MessageSquarePlus } from 'lucide-react';

export default function Header({ user, onUpdateProfile, onNewChat }) {
  const [showProfile, setShowProfile] = useState(false);
  const [showMCP, setShowMCP] = useState(false);
  const [showOrders, setShowOrders] = useState(false);

  const handleLogout = () => {
    localStorage.removeItem('token');
    window.location.reload();
  };

  return (
    <header className="bg-white border-b px-6 py-3 flex items-center justify-between shadow-sm z-30">
      <div className="flex items-center gap-4">
        <h1 className="text-xl font-bold text-twiggy-orange tracking-tight">TWIGGY GENIE</h1>
        <div className="hidden md:flex items-center gap-2">
          <span className="bg-orange-50 text-twiggy-orange text-[10px] px-2 py-1 rounded font-bold border border-orange-100 uppercase">
            {user.city}
          </span>
          <span className="bg-emerald-50 text-emerald-700 text-[10px] px-2 py-1 rounded font-bold border border-emerald-100 uppercase">
            {user.diet}
          </span>
          <span className="bg-gray-100 text-gray-600 text-[10px] px-2 py-1 rounded font-bold border border-gray-200">
            ₹{user.default_budget}
          </span>
        </div>
      </div>

      <div className="flex items-center gap-3 md:gap-6">
        <button 
          onClick={onNewChat}
          className="flex items-center gap-1 text-sm font-bold text-twiggy-orange hover:text-orange-600 transition-colors"
          title="Start Fresh Chat"
        >
          <MessageSquarePlus size={18} />
          <span className="hidden sm:inline">New Chat</span>
        </button>

        <button 
          onClick={() => setShowOrders(true)}
          className="flex items-center gap-1 text-sm font-medium text-gray-600 hover:text-twiggy-orange transition-colors"
        >
          <ClipboardList size={18} />
          <span className="hidden sm:inline">Orders</span>
        </button>

        <button 
          onClick={() => setShowMCP(true)}
          className="flex items-center gap-1 text-sm font-medium text-gray-600 hover:text-twiggy-orange transition-colors"
        >
          <Cpu size={18} />
          <span className="hidden sm:inline">MCP</span>
        </button>

        <button 
          onClick={() => setShowProfile(true)}
          className="flex items-center gap-1 text-sm font-medium text-gray-600 hover:text-twiggy-orange transition-colors"
        >
          <div className="flex items-center gap-2">
            <User size={18} />
            {user.name && (
              <span className="hidden sm:inline-block bg-orange-100 text-twiggy-orange px-2 py-0.5 rounded-full text-[10px] font-bold">
                {user.name}
              </span>
            )}
            {!user.name && <span className="hidden sm:inline">Profile</span>}
          </div>
        </button>

        <button 
          onClick={handleLogout}
          className="flex items-center gap-1 text-sm font-medium text-red-500 hover:text-red-700 transition-colors ml-2"
        >
          <LogOut size={18} />
          <span className="hidden sm:inline">Logout</span>
        </button>
      </div>

      {showProfile && <ProfileModal user={user} onClose={() => setShowProfile(false)} onUpdate={onUpdateProfile} />}
      {showMCP && <MCPModal user={user} onClose={() => setShowMCP(false)} />}
      {showOrders && <PastOrdersModal onClose={() => setShowOrders(false)} />}
    </header>
  );
}
