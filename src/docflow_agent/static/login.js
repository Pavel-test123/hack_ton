const TOKEN_KEY = "docflow_token";

const state = {
  token: localStorage.getItem(TOKEN_KEY) || "",
  mode: "login",
};

const els = {
  tabLogin: document.getElementById("tab-login"),
  tabRegister: document.getElementById("tab-register"),
  loginForm: document.getElementById("login-form"),
  registerForm: document.getElementById("register-form"),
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

function setMode(mode) {
  state.mode = mode;
  els.currentUser.classList.add("hidden");
  els.tabLogin.classList.toggle("active", mode === "login");
  els.tabRegister.classList.toggle("active", mode === "register");
  els.loginForm.classList.toggle("hidden", mode !== "login");
  els.registerForm.classList.toggle("hidden", mode !== "register");
  setStatus("");
}

function showCurrentUser(user) {
  els.loginForm.classList.add("hidden");
  els.registerForm.classList.add("hidden");
  els.currentUser.classList.remove("hidden");
  els.currentName.textContent = user.display_name || user.username;
  els.currentRole.textContent = `${user.username} · ${ROLE_LABELS[user.role] || user.role}`;
}

async function request(path, payload) {
  const headers = { "Content-Type": "application/json" };
  if (state.token) headers.Authorization = `Bearer ${state.token}`;
  const response = await fetch(path, {
    method: "POST",
    headers,
    body: JSON.stringify(payload),
  });
  if (!response.ok) {
    let message = `HTTP ${response.status}`;
    try {
      const data = await response.json();
      if (Array.isArray(data.detail)) {
        message = data.detail
          .map((item) => `${(item.loc || []).join(".")}: ${item.msg}`)
          .join("; ");
      } else {
        message = data.message || data.detail || message;
      }
    } catch {
      // ignore non-json errors
    }
    throw new Error(message);
  }
  return response.json();
}

function storeAuth(result) {
  state.token = result.access_token;
  localStorage.setItem(TOKEN_KEY, state.token);
  setStatus("Вход выполнен. Переходим к документам...");
  window.location.href = "/";
}

async function login(event) {
  event.preventDefault();
  const username = document.getElementById("login-username").value.trim();
  const password = document.getElementById("login-password").value;
  setStatus("Проверяю логин и пароль...");
  try {
    storeAuth(await request("/api/v1/auth/login", { username, password }));
  } catch (error) {
    setStatus(`Ошибка входа: ${error.message}`, true);
  }
}

async function register(event) {
  event.preventDefault();
  const username = document.getElementById("register-username").value.trim();
  const password = document.getElementById("register-password").value;
  const displayName = document.getElementById("register-name").value.trim();
  setStatus("Создаю аккаунт...");
  try {
    storeAuth(
      await request("/api/v1/auth/register", {
        username,
        password,
        display_name: displayName || null,
      }),
    );
  } catch (error) {
    setStatus(`Ошибка регистрации: ${error.message}`, true);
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
  els.tabLogin.classList.add("active");
  els.tabRegister.classList.remove("active");
  setStatus("Вы вышли из аккаунта.");
}

els.tabLogin.addEventListener("click", () => setMode("login"));
els.tabRegister.addEventListener("click", () => setMode("register"));
els.loginForm.addEventListener("submit", login);
els.registerForm.addEventListener("submit", register);
els.logout.addEventListener("click", logout);

checkSession().then((authorized) => {
  if (!authorized) setMode("login");
});
