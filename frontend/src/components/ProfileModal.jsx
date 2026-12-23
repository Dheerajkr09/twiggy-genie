import React, { useState } from 'react';
import { apiFetch } from '../api';
import { X } from 'lucide-react';

const DIET_OPTIONS = ['veg', 'jain', 'eggetarian', 'nonveg'];
const ALLERGEN_OPTIONS = ['peanut', 'dairy', 'soy', 'gluten', 'egg', 'shellfish', 'tree_nut'];
const CITIES = ['Bengaluru', 'Mumbai', 'Delhi', 'Hyderabad', 'Chennai', 'Pune'];

export default function ProfileModal({ user, onClose, onUpdate }) {
  const [formData, setFormData] = useState({ ...user });
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setLoading(true);
    try {
      const payload = {
        name: formData.name,
        city: formData.city,
        address: formData.address,
        diet: formData.diet,
        allergens: formData.allergens,
        default_budget: formData.default_budget
      };
      await apiFetch('/profile', {
        method: 'PUT',
        body: JSON.stringify(payload),
      });
      onUpdate();
      onClose();
    } catch (err) {
      alert(err.message);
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
              <span className="text-sm font-bold text-twiggy-orange">₹{formData.default_budget}</span>
            </div>
            <input 
              type="range" min="100" max="5000" step="100"
              className="w-full accent-twiggy-orange"
              value={formData.default_budget} onChange={e => setFormData({...formData, default_budget: parseInt(e.target.value)})}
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
