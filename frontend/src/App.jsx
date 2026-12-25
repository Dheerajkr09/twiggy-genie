import React, { useState, useEffect, useCallback } from 'react';
import AuthScreen from './components/AuthScreen';
import Header from './components/Header';
import Chat from './components/Chat';
import Sidebar from './components/Sidebar';
import { apiFetch } from './api';

function App() {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);
  const [cart, setCart] = useState(null);
  const [activeOrder, setActiveOrder] = useState(null);
  const [sessionId, setSessionId] = useState(null);

  const fetchProfile = useCallback(async () => {
    try {
      const userData = await apiFetch('/profile');
      setUser(userData);
      
      // Load or Create Session
      const key = `twiggy_session_${userData.id}`;
      let sid = localStorage.getItem(key);
      if (!sid) {
        sid = Math.random().toString(36).substring(7);
        localStorage.setItem(key, sid);
      }
      setSessionId(sid);
      return userData;
    } catch (err) {
      setUser(null);
      return null;
    } finally {
      setLoading(false);
    }
  }, []);

  const fetchCart = useCallback(async () => {
    try {
      const cartData = await apiFetch('/cart');
      setCart(cartData);
    } catch (err) {
      console.error('Failed to fetch cart', err);
    }
  }, []);

  const restoreActiveOrder = useCallback(async () => {
    try {
      const orders = await apiFetch('/orders');
      const active = orders.find(o => !['DELIVERED', 'CANCELLED'].includes(o.status));
      if (active) {
        setActiveOrder(active);
      }
    } catch (err) {
      console.error('Failed to restore order', err);
    }
  }, []);

  useEffect(() => {
    const token = localStorage.getItem('token');
    if (token) {
      fetchProfile().then((userData) => {
        if (userData) {
          fetchCart();
          restoreActiveOrder();
        }
      });
    } else {
      setLoading(false);
    }
  }, [fetchProfile, fetchCart, restoreActiveOrder]);

  const handleProfileUpdated = useCallback(async () => {
    await fetchProfile();
    await fetchCart();
  }, [fetchProfile, fetchCart]);

  const handleNewChat = () => {
    if (!user) return;
    const sid = Math.random().toString(36).substring(7);
    localStorage.setItem(`twiggy_session_${user.id}`, sid);
    setSessionId(sid);
  };

  if (loading) {
    return <div className="h-screen flex items-center justify-center bg-gray-50 text-twiggy-orange font-bold animate-pulse">Loading Twiggy Genie...</div>;
  }

  if (!user) {
    return <AuthScreen onLogin={() => {
      fetchProfile();
      fetchCart();
      restoreActiveOrder();
    }} />;
  }

  return (
    <div className="h-screen flex flex-col overflow-hidden bg-gray-50">
      <Header user={user} onUpdateProfile={handleProfileUpdated} onNewChat={handleNewChat} />
      <div className="flex-1 flex flex-col lg:flex-row overflow-hidden">
        <main className="flex-1 overflow-hidden border-r">
          {sessionId && (
            <Chat 
              key={sessionId}
              user={user}
              sessionId={sessionId} 
              onCartUpdate={fetchCart} 
              onOrderUpdate={(order) => setActiveOrder(order)}
            />
          )}
        </main>
        <aside className="w-full lg:w-96 bg-white overflow-y-auto custom-scrollbar shadow-xl z-10">
          <Sidebar 
            user={user}
            cart={cart} 
            onCartUpdate={fetchCart} 
            activeOrder={activeOrder}
            onOrderComplete={() => {
              setActiveOrder(null);
              fetchCart();
            }}
            onOrderUpdate={(order) => setActiveOrder(order)}
          />
        </aside>
      </div>
    </div>
  );
}

export default App;
