/* Проверки на странице: форма контактов и меню на узком экране. */
document.addEventListener("DOMContentLoaded", function () {
  bindContactCheck();
  bindMenu();
  markCurrentLink();
  bindToasts();
});

function bindToasts() {
  document.querySelectorAll(".toast-close").forEach(function (button) {
    button.addEventListener("click", function () {
      var item = button.closest("li");
      if (item) {
        item.remove();
      }
    });
  });
  document.querySelectorAll(".toast.lock[data-until]").forEach(function (item) {
    var timer = setInterval(function () {
      if (!tickLock(item)) {
        clearInterval(timer);
      }
    }, 1000);
    tickLock(item);
  });
}

function tickLock(item) {
  var until = new Date(item.getAttribute("data-until")).getTime();
  if (!until) {
    return false;
  }
  var left = Math.max(0, Math.floor((until - Date.now()) / 1000));
  if (left <= 0) {
    item.remove();
    return false;
  }
  var minutes = Math.floor(left / 60);
  var secs = left % 60;
  var label = minutes + ":" + (secs < 10 ? "0" : "") + secs;
  var text = item.querySelector(".toast-text");
  if (text) {
    text.textContent = "Превышен лимит попыток. Повторите попытку входа через " + label + ".";
  }
  return true;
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
        showFormError(form, "Напишите сообщение чуть подробнее.");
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
  var button = document.createElement("button");
  button.type = "button";
  button.className = "menu-toggle";
  button.textContent = "Меню";
  button.addEventListener("click", function () {
    var open = nav.classList.toggle("open");
    button.setAttribute("aria-expanded", open ? "true" : "false");
  });
  nav.parentNode.insertBefore(button, nav);
}

function markCurrentLink() {
  var path = window.location.pathname;
  document.querySelectorAll(".menu a").forEach(function (link) {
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

document.addEventListener("DOMContentLoaded", function () {
  document.querySelectorAll("input[name='phone']").forEach(function (input) {
    input.addEventListener("blur", function () {
      if (input.value.trim()) {
        input.value = formatPhone(input.value);
      }
    });
  });
});
