/* Проверки на странице: форма контактов и меню на узком экране. */
document.addEventListener("DOMContentLoaded", function () {
  bindContactCheck();
  bindMenu();
  markCurrentLink();
  bindToasts();
  bindPacks();
});

function bindPacks() {
  document.querySelectorAll("select.pack").forEach(function (select) {
    select.addEventListener("change", function () {
      var root = select.closest(".card, .buy-box");
      var price = root ? root.querySelector(".price") : null;
      var option = select.options[select.selectedIndex];
      if (!price || !option) {
        return;
      }
      price.textContent = "";
      var old = option.getAttribute("data-old");
      if (old) {
        var span = document.createElement("span");
        span.className = "old";
        span.textContent = old + " ₽";
        price.appendChild(span);
      }
      price.appendChild(document.createTextNode(option.getAttribute("data-price") + " ₽"));
    });
  });
}

function bindToasts() {
  document.querySelectorAll(".toast-close").forEach(function (button) {
    button.addEventListener("click", function () {
      var item = button.closest("li");
      if (item) {
        item.remove();
      }
    });
  });
  document.querySelectorAll(".toast:not(.lock)").forEach(function (item) {
    setTimeout(function () {
      item.remove();
    }, 3000);
  });
  bindLoginLock();
  bindMaintenanceNote();
}

function bindMaintenanceNote() {
  var box = document.querySelector("[data-maintenance-note]");
  if (!box) {
    return;
  }
  var mark = box.getAttribute("data-when");
  if (sessionStorage.getItem("maintenance-note") === mark) {
    box.remove();
    return;
  }
  var button = box.querySelector(".toast-close");
  if (!button) {
    return;
  }
  button.addEventListener("click", function () {
    sessionStorage.setItem("maintenance-note", mark);
    box.remove();
  });
}

function bindLoginLock() {
  var line = document.querySelector(".login-error[data-until]");
  if (!line) {
    return;
  }
  var hint = document.querySelector(".login-hint");
  var button = document.querySelector(".login-submit");
  var password = document.querySelector(".login-card input[name='password']");
  var timer = setInterval(function () {
    var until = new Date(line.getAttribute("data-until")).getTime();
    var left = Math.max(0, Math.floor((until - Date.now()) / 1000));
    if (!until || left <= 0) {
      clearInterval(timer);
      line.remove();
      if (hint) {
        hint.remove();
      }
      if (button) {
        button.disabled = false;
      }
      if (password) {
        password.disabled = false;
        password.classList.remove("bad");
      }
      return;
    }
    var minutes = Math.floor(left / 60);
    var secs = left % 60;
    var label = minutes + ":" + (secs < 10 ? "0" : "") + secs;
    if (hint) {
      hint.textContent = "Попробуйте снова через " + label + ".";
    }
  }, 1000);
}

function bindContactCheck() {
  var forms = document.querySelectorAll("form[data-check]");
  forms.forEach(function (form) {
    form.addEventListener("submit", function (event) {
      var text = form.querySelector("textarea");
      if (!text) {
        return;
      }
      var value = text.value.trim();
      if (value.length < 5) {
        event.preventDefault();
        showFormError(form, "Напишите сообщение подробнее.");
      }
    });
  });
}

function showFormError(form, message) {
  var old = form.querySelector(".js-error");
  if (old) {
    old.remove();
  }
  var note = document.createElement("p");
  note.className = "note js-error";
  note.textContent = message;
  form.prepend(note);
}

function bindMenu() {
  var nav = document.querySelector(".menu");
  if (!nav) {
    return;
  }
  function toggle(button) {
    var open = nav.classList.toggle("open");
    if (button) {
      button.setAttribute("aria-expanded", open ? "true" : "false");
    }
  }
  var button = document.createElement("button");
  button.type = "button";
  button.className = "menu-toggle";
  button.textContent = "Меню";
  button.addEventListener("click", function () {
    toggle(button);
  });
  nav.parentNode.insertBefore(button, nav);
  document.querySelectorAll(".tab-menu").forEach(function (tab) {
    tab.addEventListener("click", function () {
      toggle(tab);
    });
  });
}

function markCurrentLink() {
  var path = window.location.pathname;
  document.querySelectorAll(".menu a, .desk-nav a, .tabbar a").forEach(function (link) {
    if (link.getAttribute("href") === path) {
      link.setAttribute("aria-current", "page");
    }
  });
}

function onlyDigits(value) {
  return (value || "").replace(/\D/g, "");
}

function formatPhone(value) {
  var digits = onlyDigits(value).slice(0, 11);
  if (!digits) {
    return "";
  }
  if (digits[0] === "8") {
    digits = "7" + digits.slice(1);
  }
  if (digits[0] !== "7") {
    digits = "7" + digits;
  }
  var parts = ["+7"];
  if (digits.length > 1) {
    parts.push(" (" + digits.slice(1, 4));
  }
  if (digits.length >= 4) {
    parts[parts.length - 1] += ")";
  }
  if (digits.length > 4) {
    parts.push(" " + digits.slice(4, 7));
  }
  if (digits.length > 7) {
    parts.push("-" + digits.slice(7, 9));
  }
  if (digits.length > 9) {
    parts.push("-" + digits.slice(9, 11));
  }
  return parts.join("");
}

function bindPolicy() {
  var box = document.getElementById("policy-box");
  if (!box) {
    return;
  }
  document.querySelectorAll(".policy-open").forEach(function (link) {
    link.addEventListener("click", function (event) {
      event.preventDefault();
      box.showModal();
    });
  });
  document.getElementById("policy-close").addEventListener("click", function () {
    box.close();
  });
}

function bindUsers() {
  var box = document.getElementById("user-box");
  var add = document.getElementById("user-add");
  if (!box || !add) {
    return;
  }
  var login = document.getElementById("user-login");
  var password = document.getElementById("user-password");
  var save = document.getElementById("user-save");
  var drop = document.getElementById("user-drop");

  function fill(data) {
    document.getElementById("user-id").value = data.id || "";
    document.getElementById("user-number").textContent = data.id || "—";
    document.getElementById("user-created").textContent = data.created || "—";
    document.getElementById("user-changed").textContent = data.changed || "—";
    login.value = data.login || "";
    document.getElementById("user-name").value = data.name || "";
    document.getElementById("user-email").value = data.email || "";
    document.getElementById("user-role").value = data.role || "buyer";
    password.value = "";
  }

  add.addEventListener("click", function () {
    fill({});
    login.disabled = false;
    login.required = true;
    password.required = true;
    save.value = "create";
    document.getElementById("user-box-title").textContent = "Новый пользователь";
    drop.hidden = true;
    box.showModal();
  });
  document.querySelectorAll(".user-open").forEach(function (button) {
    button.addEventListener("click", function () {
      fill({
        id: button.getAttribute("data-id"),
        login: button.getAttribute("data-login"),
        name: button.getAttribute("data-name"),
        email: button.getAttribute("data-email"),
        role: button.getAttribute("data-role"),
        created: button.getAttribute("data-created"),
        changed: button.getAttribute("data-changed"),
      });
      login.disabled = true;
      login.required = false;
      password.required = false;
      save.value = "save";
      document.getElementById("user-box-title").textContent = "Пользователь";
      drop.hidden = button.getAttribute("data-locked") === "1";
      box.showModal();
    });
  });
  document.getElementById("user-cancel").addEventListener("click", function () {
    box.close();
  });
}

document.addEventListener("DOMContentLoaded", function () {
  document.querySelectorAll("input[name='phone']").forEach(function (input) {
    input.addEventListener("blur", function () {
      if (input.value.trim()) {
        input.value = formatPhone(input.value);
      }
    });
  });
  bindUsers();
  bindPolicy();
});
