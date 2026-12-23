import React, { useState } from 'react';
import { apiFetch } from '../api';

const DIET_OPTIONS = ['veg', 'jain', 'eggetarian', 'nonveg'];
const ALLERGEN_OPTIONS = ['peanut', 'dairy', 'soy', 'gluten', 'egg', 'shellfish', 'tree_nut'];
const CITIES = ['Bengaluru', 'Mumbai', 'Delhi', 'Hyderabad', 'Chennai', 'Pune'];

export default function AuthScreen({ onLogin }) {
  const [isLogin, setIsLogin] = useState(true);
  const [showPassword, setShowPassword] = useState(false);
  const [formData, setFormData] = useState({
    email: '', password: '', confirmPassword: '', name: '', city: 'Bengaluru', address: '', diet: 'veg', allergens: [], budget: 500
  });
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');
  const [loading, setLoading] = useState(false);

  const passwordRequirements = [
    { label: '8+ characters', test: v => v.length >= 8 },
    { label: 'Uppercase', test: v => /[A-Z]/.test(v) },
    { label: 'Lowercase', test: v => /[a-z]/.test(v) },
    { label: 'Number', test: v => /[0-9]/.test(v) },
    { label: 'Special char', test: v => /[!@#$%^&*()_+\-=[\]{}|;:,.<>/?~]/.test(v) },
    { label: 'No spaces', test: v => v.length > 0 && !/\s/.test(v) },
  ];

  const validate = () => {
    if (!isLogin) {
      if (formData.name.trim().length < 2) return "Name must be at least 2 characters.";
      if (!/[A-Za-z]/.test(formData.name)) return "Name must contain letters.";
      if (!/^[A-Za-z0-9 ._-]+$/.test(formData.name)) return "Name contains invalid characters.";
      if (/[<>;'"]/.test(formData.name)) return "Name contains restricted characters.";
      
      if (formData.address.trim().length < 4) return "Address must be at least 4 characters.";

      for (const req of passwordRequirements) {
        if (!req.test(formData.password)) return `Password requirement failed: ${req.label}`;
      }

      if (formData.password !== formData.confirmPassword) return "Passwords do not match.";

      const localPart = formData.email.split('@')[0].toLowerCase();
      if (localPart.length >= 3 && formData.password.toLowerCase().includes(localPart)) {
        return "Password cannot contain your email.";
      }
      const trimmedName = formData.name.trim().toLowerCase();
      if (trimmedName.length >= 3 && formData.password.toLowerCase().includes(trimmedName)) {
        return "Password cannot contain your name.";
      }
    }
    return null;
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setSuccess('');

    const clientError = validate();
    if (clientError) {
      setError(clientError);
      return;
    }

    setLoading(true);
    try {
      const endpoint = isLogin ? '/auth/login' : '/auth/signup';
      let body;
      if (isLogin) {
        body = { email: formData.email.trim(), password: formData.password };
      } else {
        const { budget, confirmPassword, ...rest } = formData;
        body = { 
          ...rest, 
          email: formData.email.trim(),
          default_budget: budget,
          address: formData.address.trim() || "Default Address"
        };
      }
      const data = await apiFetch(endpoint, {
        method: 'POST',
        body: JSON.stringify(body),
      });

      if (isLogin) {
        localStorage.setItem('token', data.token);
        onLogin(data.user);
      } else {
        setSuccess('Account created! Please log in with your email and password.');
        setIsLogin(true);
        setFormData(prev => ({ ...prev, password: '', confirmPassword: '' }));
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const handleTabSwitch = (val) => {
    setIsLogin(val);
    setError('');
    setSuccess('');
  };

  return (
    <div className="min-h-screen flex items-center justify-center bg-twiggy-dark px-4 py-12">
      <div className="max-w-md w-full bg-white rounded-lg shadow-xl p-8">
        <div className="text-center mb-8">
          <h1 className="text-3xl font-bold text-twiggy-orange">Twiggy Genie</h1>
          <p className="text-gray-600 mt-2">AI-Powered Food Assistant</p>
        </div>

        <div className="flex border-b mb-6">
          <button 
            className={`flex-1 py-2 text-center font-medium ${isLogin ? 'text-twiggy-orange border-b-2 border-twiggy-orange' : 'text-gray-500'}`}
            onClick={() => handleTabSwitch(true)}
          >
            Log In
          </button>
          <button 
            className={`flex-1 py-2 text-center font-medium ${!isLogin ? 'text-twiggy-orange border-b-2 border-twiggy-orange' : 'text-gray-500'}`}
            onClick={() => handleTabSwitch(false)}
          >
            Sign Up
          </button>
        </div>

        {error && <div className="bg-red-50 text-red-600 p-3 rounded mb-4 text-sm">{error}</div>}
        {success && <div className="bg-green-50 text-green-600 p-3 rounded mb-4 text-sm font-medium">{success}</div>}

        <form onSubmit={handleSubmit} className="space-y-4">
          {!isLogin && (
            <>
              <input 
                type="text" placeholder="Full Name" required 
                className="w-full border p-2 rounded"
                value={formData.name} onChange={e => setFormData({...formData, name: e.target.value})}
              />
              <select 
                className="w-full border p-2 rounded"
                value={formData.city} onChange={e => setFormData({...formData, city: e.target.value})}
              >
                {CITIES.map(c => <option key={c} value={c}>{c}</option>)}
              </select>
              <input 
                type="text" placeholder="Delivery Address" required
                className="w-full border p-2 rounded"
                value={formData.address} onChange={e => setFormData({...formData, address: e.target.value})}
              />
              <div className="space-y-2">
                <label className="text-sm font-medium text-gray-700">Dietary Preference</label>
                <div className="flex flex-wrap gap-2">
                  {DIET_OPTIONS.map(d => (
                    <button 
                      key={d} type="button"
                      className={`px-3 py-1 rounded-full text-xs border ${formData.diet === d ? 'bg-twiggy-orange text-white border-twiggy-orange' : 'bg-gray-50'}`}
                      onClick={() => setFormData({...formData, diet: d})}
                    >
                      {d}
                    </button>
                  ))}
                </div>
              </div>
              <div className="space-y-2">
                <label className="text-sm font-medium text-gray-700">Allergens</label>
                <div className="flex flex-wrap gap-2">
                  {ALLERGEN_OPTIONS.map(a => (
                    <button 
                      key={a} type="button"
                      className={`px-3 py-1 rounded-full text-xs border ${formData.allergens.includes(a) ? 'bg-red-100 text-red-700 border-red-200' : 'bg-gray-50'}`}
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
                <label className="text-sm font-medium text-gray-700">Default Budget (₹{formData.budget})</label>
                <input 
                  type="range" min="100" max="5000" step="100"
                  className="w-full accent-twiggy-orange"
                  value={formData.budget} onChange={e => setFormData({...formData, budget: parseInt(e.target.value)})}
                />
              </div>
            </>
          )}

          <input 
            type="email" placeholder="Email Address" required 
            className="w-full border p-2 rounded"
            value={formData.email} onChange={e => setFormData({...formData, email: e.target.value})}
          />
          <div className="relative">
            <input 
              type={showPassword ? "text" : "password"} 
              placeholder="Password" required 
              className="w-full border p-2 rounded pr-10"
              value={formData.password} onChange={e => setFormData({...formData, password: e.target.value})}
            />
            <button 
              type="button"
              className="absolute right-2 top-2 text-gray-400 hover:text-gray-600"
              onClick={() => setShowPassword(!showPassword)}
            >
              {showPassword ? (
                <svg xmlns="http://www.w3.org/2000/svg" className="h-6 w-6" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M13.875 18.825A10.05 10.05 0 0112 19c-4.478 0-8.268-2.943-9.543-7a9.97 9.97 0 011.563-3.029m5.858.908a3 3 0 114.243 4.243M9.878 9.878l4.242 4.242M9.88 9.88l-3.29-3.29m7.532 7.532l3.29 3.29M3 3l18 18" />
                </svg>
              ) : (
                <svg xmlns="http://www.w3.org/2000/svg" className="h-6 w-6" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15 12a3 3 0 11-6 0 3 3 0 016 0z" />
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M2.458 12C3.732 7.943 7.523 5 12 5c4.478 0 8.268 2.943 9.542 7-1.274 4.057-5.064 7-9.542 7-4.477 0-8.268-2.943-9.542-7z" />
                </svg>
              )}
            </button>
          </div>

          {!isLogin && (
            <>
              <input 
                type="password" placeholder="Confirm Password" required
                className="w-full border p-2 rounded"
                value={formData.confirmPassword} onChange={e => setFormData({...formData, confirmPassword: e.target.value})}
              />
              <div className="grid grid-cols-2 gap-x-4 gap-y-1 mt-2">
                {passwordRequirements.map(req => {
                  const met = req.test(formData.password);
                  return (
                    <div key={req.label} className={`flex items-center text-xs ${met ? 'text-green-600' : 'text-gray-400'}`}>
                      <span className="mr-1">{met ? '✓' : '○'}</span>
                      {req.label}
                    </div>
                  );
                })}
              </div>
            </>
          )}

          <button 
            type="submit" disabled={loading}
            className="w-full bg-twiggy-orange text-white font-bold py-2 rounded hover:bg-orange-600 disabled:opacity-50"
          >
            {loading ? 'Processing...' : (isLogin ? 'Login' : 'Create Account')}
          </button>
        </form>
      </div>
    </div>
  );
}
