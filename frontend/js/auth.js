function initLoginPage() {
  redirectIfLoggedIn();

  const form = document.getElementById("login-form");
  if (!form) return;

  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    hideAlert("auth-alert");

    const email = document.getElementById("email").value.trim();
    const password = document.getElementById("password").value;
    const btn = document.getElementById("login-btn");

    btn.disabled = true;
    btn.textContent = "Signing in...";

    try {
      const data = await apiRequest("/api/auth/login", {
        method: "POST",
        body: JSON.stringify({ email, password }),
      });
      setSession(data.access_token, data.user);
      window.location.href = "dashboard.html";
    } catch (err) {
      showAlert("auth-alert", err.message, "error");
    } finally {
      btn.disabled = false;
      btn.textContent = "Sign In";
    }
  });
}

function initRegisterPage() {
  redirectIfLoggedIn();

  const form = document.getElementById("register-form");
  if (!form) return;

  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    hideAlert("auth-alert");

    const full_name = document.getElementById("full_name").value.trim();
    const email = document.getElementById("email").value.trim();
    const password = document.getElementById("password").value;
    const confirmPassword = document.getElementById("confirm_password").value;
    const btn = document.getElementById("register-btn");

    if (password !== confirmPassword) {
      showAlert("auth-alert", "Passwords do not match.", "error");
      return;
    }

    btn.disabled = true;
    btn.textContent = "Creating account...";

    try {
      const data = await apiRequest("/api/auth/register", {
        method: "POST",
        body: JSON.stringify({ full_name, email, password }),
      });
      setSession(data.access_token, data.user);
      window.location.href = "dashboard.html";
    } catch (err) {
      showAlert("auth-alert", err.message, "error");
    } finally {
      btn.disabled = false;
      btn.textContent = "Create Account";
    }
  });
}
