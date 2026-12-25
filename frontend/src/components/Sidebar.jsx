import React, { useState, useEffect } from 'react';
import { ShoppingCart, Package, Clock, MapPin, X, Plus, Minus, AlertTriangle, CheckCircle } from 'lucide-react';
import { apiFetch, getOrderStream } from '../api';

export default function Sidebar({ user, cart, onCartUpdate, activeOrder, onOrderComplete, onOrderUpdate }) {
  const [orderStatus, setOrderStatus] = useState(null);
  const [loading, setLoading] = useState(false);
  const [preview, setPreview] = useState(null);
  const [highValueConfirm, setHighValueConfirm] = useState(false);

  useEffect(() => {
    setPreview(null);
    setHighValueConfirm(false);
  }, [cart?.subtotal, cart?.items?.length]);

  useEffect(() => {
    if (activeOrder && activeOrder.id) {
      setOrderStatus(activeOrder);
      const cleanup = getOrderStream(activeOrder.id, (data) => {
        setOrderStatus(data);
        if (data.status === 'DELIVERED' || data.status === 'CANCELLED') {
          setTimeout(() => {
            onOrderComplete();
            setOrderStatus(null);
          }, 5000);
        }
      });
      return cleanup;
    }
  }, [activeOrder, onOrderComplete]);

  const updateQuantity = async (dishId, currentQty, delta) => {
    try {
      await apiFetch('/cart/items', {
        method: 'POST',
        body: JSON.stringify({
          dish_id: dishId,
          quantity: Math.max(0, currentQty + delta),
          update_mode: 'set'
        })
      });
      onCartUpdate();
    } catch (err) {
      alert(err.message);
    }
  };

  const handleManualOrder = async () => {
    setLoading(true);
    try {
      if (!preview) {
        const p = await apiFetch('/orders/preview', { method: 'POST' });
        setPreview(p);
      } else {
        if (preview.requires_extra_confirmation && !highValueConfirm) {
          alert("Please confirm high-value order (> ₹2,000)");
          return;
        }
        const order = await apiFetch('/orders', { 
          method: 'POST',
          body: JSON.stringify({
            confirmation_id: preview.confirmation_id,
            confirm_high_value: highValueConfirm
          })
        });
        setPreview(null);
        setHighValueConfirm(false);
        onCartUpdate(); // Clear cart in UI
        onOrderUpdate?.(order);
      }
    } catch (err) {
      alert(err.message);
    } finally {
      setLoading(false);
    }
  };

  const handleCancelOrder = async () => {
    if (!orderStatus) return;
    try {
      await apiFetch(`/orders/${orderStatus.id}/cancel`, { 
        method: 'POST',
        body: JSON.stringify({ reason: "Cancelled by user" })
      });
      onOrderComplete();
      setOrderStatus(null);
    } catch(e) { 
      alert(e.message); 
    }
  };

  const subtotal = cart?.subtotal || 0;
  const isHighValue = cart?.requires_high_value_reconfirm || subtotal > 2000;
  const budget = user?.default_budget || 2000;
  const isBudgetExceeded = subtotal > budget;

  return (
    <div className="flex flex-col h-full bg-white">
      {/* Live Order Tracker */}
      {orderStatus && (
        <div className="p-4 bg-twiggy-dark text-white space-y-4 shadow-lg border-b border-white/10 animate-in slide-in-from-top duration-300">
          <div className="flex items-center justify-between">
            <h3 className="font-bold flex items-center gap-2">
              <Package size={18} className="text-twiggy-orange" />
              Live Order Tracker
            </h3>
            <span className={`px-2 py-0.5 rounded text-[10px] font-bold ${orderStatus.status === 'CANCELLED' ? 'bg-red-500' : 'bg-twiggy-orange'}`}>
              {orderStatus.status}
            </span>
          </div>
          
          <div className="relative pt-1">
            <div className="flex mb-2 items-center justify-between text-xs">
              <div className="text-gray-400">Step: {orderStatus.status}</div>
              {orderStatus.eta_minutes > 0 && (
                <div className="text-twiggy-orange font-bold italic">Arriving in {orderStatus.eta_minutes} mins</div>
              )}
            </div>
            <div className="overflow-hidden h-2 mb-4 text-xs flex rounded bg-gray-700">
              <div 
                style={{ width: `${getStatusProgress(orderStatus.status)}%` }}
                className="shadow-none flex flex-col text-center whitespace-nowrap text-white justify-center bg-twiggy-orange transition-all duration-500"
              />
            </div>
            <div className="flex justify-between text-[8px] text-gray-500 font-bold uppercase tracking-wider">
              <span>Placed</span>
              <span>Accepted</span>
              <span>Prep</span>
              <span>Out</span>
              <span>Done</span>
            </div>
          </div>

          {['PLACED', 'ACCEPTED', 'PREPARING'].includes(orderStatus.status) && (
            <button 
              onClick={handleCancelOrder}
              className="w-full py-1.5 border border-red-500/50 text-red-500 rounded text-xs font-bold hover:bg-red-500 hover:text-white transition-colors"
            >
              Cancel Order
            </button>
          )}
        </div>
      )}

      {/* Live Cart */}
      <div className="p-4 flex-1">
        <div className="flex items-center justify-between mb-6">
          <div className="flex items-center gap-2">
            <ShoppingCart size={20} className="text-gray-400" />
            <h2 className="text-lg font-bold">Your Cart</h2>
          </div>
          <div className="flex items-center gap-2">
            <span className="text-[10px] bg-orange-50 px-2 py-1 rounded-full text-twiggy-orange font-bold border border-orange-100">
              Budget: ₹{budget}
            </span>
            {cart?.items.length > 0 && (
              <span className="text-[10px] bg-gray-100 px-2 py-1 rounded-full text-gray-500 font-bold">
                {cart.items.length} ITEMS
              </span>
            )}
          </div>
        </div>

        {!cart || cart.items.length === 0 ? (
          <div className="text-center py-12 text-gray-400">
            <div className="mb-4 flex justify-center opacity-20"><ShoppingCart size={64} /></div>
            <p className="text-sm">Your cart is empty.<br/>Tell Genie what you're craving!</p>
          </div>
        ) : (
          <div className="space-y-6">
            <div className="bg-orange-50 p-3 rounded-lg border border-orange-100 flex items-start gap-3">
              <MapPin size={16} className="text-twiggy-orange mt-0.5" />
              <div className="flex-1">
                <p className="text-xs font-bold text-twiggy-orange">{cart.restaurant_name}</p>
                <p className="text-[10px] text-gray-500 flex items-center gap-1"><Clock size={10} /> {cart.eta_minutes} mins delivery</p>
              </div>
            </div>

            <div className="space-y-4 max-h-[40vh] overflow-y-auto pr-2 custom-scrollbar">
              {cart.items.map(item => (
                <div key={item.dish_id} className="flex justify-between items-center group">
                  <div className="flex-1">
                    <p className="text-sm font-medium text-gray-800">{item.name}</p>
                    <p className="text-xs text-gray-500">₹{item.price}</p>
                  </div>
                  <div className="flex items-center gap-3 border rounded-lg p-1 bg-white shadow-sm">
                    <button onClick={() => updateQuantity(item.dish_id, item.quantity, -1)} className="text-gray-400 hover:text-twiggy-orange p-0.5"><Minus size={12} /></button>
                    <span className="text-xs font-bold min-w-[16px] text-center">{item.quantity}</span>
                    <button onClick={() => updateQuantity(item.dish_id, item.quantity, 1)} className="text-twiggy-orange hover:text-orange-600 p-0.5"><Plus size={12} /></button>
                  </div>
                  <div className="text-sm font-bold ml-4 w-16 text-right text-gray-800">₹{item.price * item.quantity}</div>
                </div>
              ))}
            </div>

            <div className="pt-4 border-t space-y-3">
              {isBudgetExceeded && (
                <div className="bg-red-50 text-red-600 p-2 rounded text-[10px] font-bold flex items-center gap-2 border border-red-100">
                  <AlertTriangle size={14} /> BUDGET EXCEEDED! (Limit: ₹{budget})
                </div>
              )}
              {isHighValue && (
                <div className="bg-amber-50 text-amber-700 p-2 rounded text-[10px] font-bold flex items-center gap-2 border border-amber-100">
                  <AlertTriangle size={14} /> HIGH VALUE (&gt; ₹2,000) REQUIRES CONFIRMATION
                </div>
              )}

              {preview && (
                <div className="bg-blue-50 border border-blue-100 p-3 rounded-lg space-y-2 animate-in fade-in zoom-in-95 duration-200">
                  <div className="flex justify-between items-center text-xs">
                    <span className="font-bold text-blue-800 uppercase tracking-tight">Order Preview</span>
                    <button onClick={() => setPreview(null)} className="text-blue-400 hover:text-blue-600"><X size={14} /></button>
                  </div>
                  <div className="text-[10px] text-blue-700 flex justify-between">
                    <span>Items Total:</span>
                    <span>₹{preview.subtotal}</span>
                  </div>
                  <div className="text-[10px] text-blue-700 flex justify-between font-bold">
                    <span>Final Amount:</span>
                    <span>₹{preview.subtotal}</span>
                  </div>
                  {preview.requires_extra_confirmation && (
                    <label className="flex items-center gap-2 pt-1 cursor-pointer">
                      <input 
                        type="checkbox" checked={highValueConfirm} 
                        onChange={e => setHighValueConfirm(e.target.checked)}
                        className="rounded border-blue-300 text-blue-600 focus:ring-blue-500"
                      />
                      <span className="text-[10px] font-bold text-blue-800">Yes, confirm order &gt; ₹2,000</span>
                    </label>
                  )}
                </div>
              )}
              
              <div className="flex justify-between items-center py-1">
                <span className="text-sm text-gray-500">Subtotal</span>
                <span className="text-lg font-bold text-twiggy-dark">₹{subtotal}</span>
              </div>

              <button 
                disabled={loading || cart.items.length === 0}
                onClick={handleManualOrder}
                className={`w-full py-3 rounded-xl font-bold text-white shadow-lg transition-all ${isHighValue ? 'bg-amber-500 hover:bg-amber-600' : 'bg-twiggy-orange hover:bg-orange-600'} disabled:opacity-50`}
              >
                {loading ? 'Processing...' : (preview ? 'Confirm & Place Order' : 'Place Order')}
              </button>
              <p className="text-[9px] text-center text-gray-400 pt-1">
                Taxes and delivery fee included. All orders are final.
              </p>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

function getStatusProgress(status) {
  const steps = {
    'PLACED': 20,
    'ACCEPTED': 40,
    'PREPARING': 60,
    'OUT_FOR_DELIVERY': 80,
    'DELIVERED': 100,
    'CANCELLED': 100
  };
  return steps[status] || 0;
}
