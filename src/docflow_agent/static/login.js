const TOKEN_KEY = "docflow_token";

const state = {
  token: localStorage.getItem(TOKEN_KEY) || "",
};

const els = {
  loginForm: document.getElementById("login-form"),
  currentUser: document.getElementById("current-user"),
  currentName: document.getElementById("current-name"),
  currentRole: document.getElementById("current-role"),
  logout: document.getElementById("logout"),
  status: document.getElementById("status"),
};

const ROLE_LABELS = {
  admin: "Администратор",
  user: "Пользователь",
};

function setStatus(message, isError = false) {
  els.status.textContent = message;
  els.status.classList.toggle("error", isError);
}

function showCurrentUser(user) {
  els.loginForm.classList.add("hidden");
  els.currentUser.classList.remove("hidden");
  els.currentName.textContent = user.display_name || user.username;
  els.currentRole.textContent = `${user.username} · ${ROLE_LABELS[user.role] || user.role}`;
}

async function login(event) {
  event.preventDefault();
  const username = document.getElementById("login-username").value.trim();
  const password = document.getElementById("login-password").value;
  setStatus("Проверяю логин и пароль...");
  try {
    const response = await fetch("/api/v1/auth/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ username, password }),
    });
    if (!response.ok) {
      let message = `HTTP ${response.status}`;
      try {
        const data = await response.json();
        message = data.message || data.detail || message;
      } catch {
        // ignore non-json errors
      }
      throw new Error(message);
    }
    const result = await response.json();
    state.token = result.access_token;
    localStorage.setItem(TOKEN_KEY, state.token);
    setStatus("Вход выполнен. Переходим к документам...");
    window.location.href = "/";
  } catch (error) {
    setStatus(`Ошибка входа: ${error.message}`, true);
  }
}

async function checkSession() {
  if (!state.token) return false;
  try {
    const response = await fetch("/api/v1/auth/me", {
      headers: { Authorization: `Bearer ${state.token}` },
    });
    if (!response.ok) return false;
    showCurrentUser(await response.json());
    return true;
  } catch {
    return false;
  }
}

function logout() {
  localStorage.removeItem(TOKEN_KEY);
  state.token = "";
  els.currentUser.classList.add("hidden");
  els.loginForm.classList.remove("hidden");
  setStatus("Вы вышли из аккаунта.");
}

els.loginForm.addEventListener("submit", login);
els.logout.addEventListener("click", logout);

checkSession().then((authorized) => {
  if (!authorized) {
    els.loginForm.classList.remove("hidden");
    els.currentUser.classList.add("hidden");
  }
});
