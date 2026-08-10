/* auth.js — Auth page validation | Feature: Registration/Login/Password Reset */

// Shared password-strength meter — used by register.html and reset_password.html
// so both pages render identical bars/labels (no duplicated logic).
function updateStrength(v) {
  let s = 0;
  if (v.length >= 8) s++;
  if (/[A-Z]/.test(v)) s++;
  if (/[0-9]/.test(v)) s++;
  if (/[^A-Za-z0-9]/.test(v)) s++;
  const colors = ['', '#ef4444', '#f97316', '#eab308', '#10b981'];
  const labels = ['', 'Weak', 'Fair', 'Good', 'Strong'];
  for (let n = 1; n <= 4; n++) {
    const b = document.getElementById('psb' + n);
    if (b) b.style.background = n <= s ? colors[s] : 'rgba(255,255,255,0.07)';
  }
  const lbl = document.getElementById('psLabel');
  if (lbl) { lbl.textContent = labels[s] || ''; lbl.style.color = colors[s] || ''; }
}

document.addEventListener('DOMContentLoaded', () => {

  // Password visibility toggles
  document.querySelectorAll('.pwd-eye').forEach(btn => {
    btn.addEventListener('click', () => {
      const parent = btn.closest('.auth-input-wrap') || btn.closest('.pwd-input-wrap');
      const inp  = parent ? parent.querySelector('input') : null;
      const ico  = btn.querySelector('[data-lucide]');
      if (!inp || !ico) return;
      const show = inp.type === 'password';
      inp.type   = show ? 'text' : 'password';
      ico.setAttribute('data-lucide', show ? 'eye-off' : 'eye');
      lucide.createIcons();
    });
  });

  // Live email validation colour
  const emailInp = document.querySelector('input[type="email"]');
  if (emailInp) {
    emailInp.addEventListener('blur', () => {
      const ok = /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(emailInp.value);
      emailInp.style.borderColor = emailInp.value.length === 0 ? '' :
        ok ? 'rgba(16,185,129,.5)' : 'rgba(239,68,68,.4)';
    });
  }

  // Confirm password match
  const pwd1 = document.getElementById('regPwd');
  const pwd2 = document.querySelector('input[name="confirm_password"]');
  if (pwd1 && pwd2) {
    const check = () => {
      if (!pwd2.value) return;
      const match = pwd1.value === pwd2.value;
      pwd2.style.borderColor = match ? 'rgba(16,185,129,.5)' : 'rgba(239,68,68,.4)';
    };
    pwd1.addEventListener('input', check);
    pwd2.addEventListener('input', check);
  }

});
