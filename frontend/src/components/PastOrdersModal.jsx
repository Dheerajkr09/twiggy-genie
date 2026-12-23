import React, { useState, useEffect } from 'react';
import { apiFetch } from '../api';
import { X, Package, Clock, ChevronRight, ClipboardList } from 'lucide-react';

export default function PastOrdersModal({ onClose }) {
  const [orders, setOrders] = useState([]);
  const [loading, setLoading] = useState(true);
  const [expandedId, setExpandedId] = useState(null);

  useEffect(() => {
    fetchOrders();
  }, []);

  const fetchOrders = async () => {
    try {
      const data = await apiFetch('/orders');
      setOrders(data);
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="fixed inset-0 bg-twiggy-dark/80 backdrop-blur-sm z-50 flex items-center justify-center p-4">
      <div className="bg-white rounded-2xl w-full max-w-2xl max-h-[80vh] flex flex-col shadow-2xl">
        <div className="p-6 border-b flex items-center justify-between">
          <div className="flex items-center gap-3">
            <ClipboardList className="text-twiggy-orange" />
            <h2 className="text-xl font-bold">Past Orders</h2>
          </div>
          <button onClick={onClose} className="p-2 hover:bg-gray-100 rounded-full transition-colors"><X /></button>
        </div>

        <div className="flex-1 overflow-y-auto p-6 space-y-4 custom-scrollbar">
          {loading ? (
            <div className="text-center py-12 text-gray-400 animate-pulse">Loading order history...</div>
          ) : orders.length === 0 ? (
            <div className="text-center py-12 text-gray-400">
              <Package size={48} className="mx-auto mb-4 opacity-20" />
              <p>No orders yet. Start chatting with Genie!</p>
            </div>
          ) : (
            orders.map(order => (
              <div key={order.id} className="border rounded-xl p-4 hover:border-twiggy-orange transition-all group bg-gray-50/50">
                <div className="flex justify-between items-start mb-3">
                  <div>
                    <p className="text-xs font-bold text-gray-400 uppercase tracking-wider">Order #{order.id.slice(-6)}</p>
                    <p className="text-sm font-bold text-gray-800">{new Date(order.created_at).toLocaleDateString(undefined, { dateStyle: 'long' })}</p>
                  </div>
                  <span className={`px-3 py-1 rounded-full text-[10px] font-bold uppercase ${getStatusColor(order.status)}`}>
                    {order.status}
                  </span>
                </div>
                <div className="space-y-1">
                  {order.items_snapshot && order.items_snapshot.map((item, idx) => (
                    <div key={idx} className="text-xs text-gray-600 flex justify-between">
                      <span>{item.quantity}x {item.name}</span>
                      <span>₹{item.price * item.quantity}</span>
                    </div>
                  ))}
                </div>
                {expandedId === order.id && (
                  <div className="mt-3 pt-3 border-t border-dashed text-[10px] text-gray-500 space-y-1 animate-in fade-in slide-in-from-top-1 duration-200">
                    <p><span className="font-bold uppercase">Address:</span> {order.delivery_address}</p>
                    <p><span className="font-bold uppercase">ETA:</span> {order.eta_minutes} mins</p>
                    {order.cancellation_reason && (
                      <p className="text-red-500"><span className="font-bold uppercase">Cancelled:</span> {order.cancellation_reason}</p>
                    )}
                  </div>
                )}
                <div className="mt-4 pt-3 border-t flex justify-between items-center">
                  <div className="text-sm font-bold text-twiggy-dark">Total: ₹{order.total}</div>
                  <button 
                    onClick={() => setExpandedId(expandedId === order.id ? null : order.id)}
                    className="text-xs font-bold text-twiggy-orange flex items-center gap-1 group-hover:translate-x-1 transition-transform"
                  >
                    {expandedId === order.id ? 'Hide Details' : 'View Details'} <ChevronRight size={14} className={expandedId === order.id ? 'rotate-90' : ''} />
                  </button>
                </div>
              </div>
            ))
          )}
        </div>
      </div>
    </div>
  );
}

function getStatusColor(status) {
  switch (status) {
    case 'DELIVERED': return 'bg-emerald-100 text-emerald-700';
    case 'CANCELLED': return 'bg-red-100 text-red-700';
    default: return 'bg-orange-100 text-twiggy-orange';
  }
}
