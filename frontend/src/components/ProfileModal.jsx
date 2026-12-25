import React, { useState, useEffect } from 'react';
import { apiFetch } from '../api';
import { X } from 'lucide-react';

const DIET_OPTIONS = ['veg', 'jain', 'eggetarian', 'nonveg'];
const ALLERGEN_OPTIONS = ['peanut', 'dairy', 'soy', 'gluten', 'egg', 'shellfish', 'tree_nut'];
const CITIES = ['Bengaluru', 'Mumbai', 'Delhi', 'Hyderabad', 'Chennai', 'Pune'];

export default function ProfileModal({ user, onClose, onUpdate }) {
  const [formData, setFormData] = useState({ ...user });
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    setFormData({ ...user });
  }, [user]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    const parsedBudget = parseInt(formData.default_budget, 10);
    if (!Number.isFinite(parsedBudget) || parsedBudget < 50) {
      setError('Budget must be at least ₹50.');
      return;
    }
    setLoading(true);
    try {
      const payload = {
        name: formData.name,
        city: formData.city,
        address: formData.address,
        diet: formData.diet,
        allergens: formData.allergens,
        default_budget: parsedBudget
      };
      await apiFetch('/profile', {
        method: 'PUT',
        body: JSON.stringify(payload),
      });
      await onUpdate();
      onClose();
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50 p-4">
      <div className="bg-white rounded-lg w-full max-w-md shadow-2xl">
        <div className="flex items-center justify-between p-4 border-b">
          <h2 className="text-lg font-bold">Edit Profile</h2>
          <button onClick={onClose}><X size={20} /></button>
        </div>
        <form onSubmit={handleSubmit} className="p-4 space-y-4">
          {error && <div className="bg-red-50 text-red-600 p-2.5 rounded text-xs font-medium">{error}</div>}
          <div className="space-y-1">
            <label className="text-xs font-bold text-gray-500 uppercase">Full Name</label>
            <input 
              type="text" className="w-full border p-2 rounded text-sm"
              value={formData.name || ''} onChange={e => setFormData({...formData, name: e.target.value})}
              placeholder="Your name"
            />
          </div>

          <div className="grid grid-cols-2 gap-4">
            <div className="space-y-1">
              <label className="text-xs font-bold text-gray-500 uppercase">City</label>
              <select 
                className="w-full border p-2 rounded text-sm"
                value={formData.city} onChange={e => setFormData({...formData, city: e.target.value})}
              >
                {CITIES.map(c => <option key={c} value={c}>{c}</option>)}
              </select>
            </div>
            <div className="space-y-1">
              <label className="text-xs font-bold text-gray-500 uppercase">Diet</label>
              <select 
                className="w-full border p-2 rounded text-sm"
                value={formData.diet} onChange={e => setFormData({...formData, diet: e.target.value})}
              >
                {DIET_OPTIONS.map(d => <option key={d} value={d}>{d}</option>)}
              </select>
            </div>
          </div>

          <div className="space-y-1">
            <label className="text-xs font-bold text-gray-500 uppercase">Address</label>
            <input 
              type="text" className="w-full border p-2 rounded text-sm"
              value={formData.address} onChange={e => setFormData({...formData, address: e.target.value})}
            />
          </div>

          <div className="space-y-1">
            <label className="text-xs font-bold text-gray-500 uppercase">Allergens</label>
            <div className="flex flex-wrap gap-2 pt-1">
              {ALLERGEN_OPTIONS.map(a => (
                <button 
                  key={a} type="button"
                  className={`px-3 py-1 rounded-full text-[10px] font-bold border uppercase transition-colors ${formData.allergens.includes(a) ? 'bg-red-500 text-white border-red-500' : 'bg-gray-50 text-gray-400'}`}
                  onClick={() => {
                    const next = formData.allergens.includes(a) 
                      ? formData.allergens.filter(x => x !== a) 
                      : [...formData.allergens, a];
                    setFormData({...formData, allergens: next});
                  }}
                >
                  {a}
                </button>
              ))}
            </div>
          </div>

          <div className="space-y-1">
            <div className="flex justify-between items-center">
              <label className="text-xs font-bold text-gray-500 uppercase">Default Budget</label>
              <div className="flex items-center gap-1">
                <span className="text-sm font-bold text-twiggy-orange">₹</span>
                <input
                  type="number"
                  min="50"
                  max="10000"
                  step="50"
                  className="w-24 border rounded px-2 py-0.5 text-sm font-bold text-twiggy-orange text-right"
                  value={formData.default_budget ?? ''}
                  onChange={e => setFormData({
                    ...formData,
                    default_budget: e.target.value === '' ? '' : parseInt(e.target.value, 10)
                  })}
                />
              </div>
            </div>
            <input 
              type="range" min="100" max="5000" step="50"
              className="w-full accent-twiggy-orange"
              value={Math.min(5000, Math.max(100, Number(formData.default_budget) || 500))}
              onChange={e => setFormData({...formData, default_budget: parseInt(e.target.value, 10)})}
            />
          </div>

          <button 
            type="submit" disabled={loading}
            className="w-full bg-twiggy-orange text-white font-bold py-2 rounded hover:bg-orange-600 transition-colors disabled:opacity-50"
          >
            {loading ? 'Saving...' : 'Update Profile'}
          </button>
        </form>
      </div>
    </div>
  );
}
