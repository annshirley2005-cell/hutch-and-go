// Simple login and sign-up form validation with strict Gmail checks

var loginForm = document.getElementById("login-form");

if (loginForm) {
    var usernameInput = document.getElementById("login-username");
    var passwordInput = document.getElementById("login-password");
    var usernameError = document.getElementById("username-error");
    var passwordError = document.getElementById("password-error");
    var statusMessage = document.getElementById("login-status");

    function setError(input, errorBox, message) {
        if (!errorBox) return;
        errorBox.textContent = message;
        if (message) {
            input.setAttribute("aria-invalid", "true");
        } else {
            input.removeAttribute("aria-invalid");
        }
    }

    function checkUsername() {
        var value = usernameInput.value.trim();
        var message = "";
        if (value === "") {
            message = "Please enter your username or email address.";
        }
        setError(usernameInput, usernameError, message);
        return message === "";
    }

    function checkPassword() {
        var value = passwordInput.value;
        var message = "";
        if (value === "") {
            message = "Please enter your password.";
        }
        setError(passwordInput, passwordError, message);
        return message === "";
    }

    loginForm.addEventListener("submit", function (event) {
        var usernameIsValid = checkUsername();
        var passwordIsValid = checkPassword();

        if (!usernameIsValid || !passwordIsValid) {
            event.preventDefault();
            if (statusMessage) {
                statusMessage.className = "form-status error";
                statusMessage.textContent = "Please enter your username and password.";
            }
            if (!usernameIsValid) {
                usernameInput.focus();
            } else {
                passwordInput.focus();
            }
        } else {
            if (statusMessage) {
                statusMessage.className = "form-status success";
                statusMessage.textContent = "Signing in...";
            }
        }
    });

    if (usernameInput) {
        usernameInput.addEventListener("input", function () {
            if (usernameInput.getAttribute("aria-invalid") === "true") {
                checkUsername();
            }
        });
    }

    if (passwordInput) {
        passwordInput.addEventListener("input", function () {
            if (passwordInput.getAttribute("aria-invalid") === "true") {
                checkPassword();
            }
        });
    }
}

// Add simple validation for the sign-up form.
var signupForm = document.getElementById("signup-form");

if (signupForm) {
    var nameInput = document.getElementById("signup-name");
    var emailInput = document.getElementById("signup-email");
    var newUsernameInput = document.getElementById("signup-username");
    var newPasswordInput = document.getElementById("signup-password");
    var confirmInput = document.getElementById("signup-confirm");
    var nameError = document.getElementById("name-error");
    var emailError = document.getElementById("email-error");
    var newUsernameError = document.getElementById("signup-username-error");
    var newPasswordError = document.getElementById("signup-password-error");
    var confirmError = document.getElementById("confirm-error");
    var signupStatus = document.getElementById("signup-status");

    // Checks for a valid email address (supports @gmail.com and standard domain formats)
    var signupGmailPattern = /^[a-zA-Z0-9._%+-]+@([a-zA-Z0-9.-]+\.[a-zA-Z]{2,}|gmail\.com)$/i;
    var signupUsernamePattern = /^[a-zA-Z0-9._-]{3,50}$/;

    function setSignupError(input, errorBox, message) {
        errorBox.textContent = message;

        if (message) {
            input.setAttribute("aria-invalid", "true");
        } else {
            input.removeAttribute("aria-invalid");
        }
    }

    function checkName() {
        var value = nameInput.value.trim();
        var message = "";

        if (value === "") {
            message = "Please enter your full name.";
        } else if (value.length < 2) {
            message = "Full name must contain at least 2 characters.";
        }

        setSignupError(nameInput, nameError, message);
        return message === "";
    }

    function checkEmail() {
        var value = emailInput.value.trim();
        var message = "";

        if (value === "") {
            message = "Please enter your email address.";
        } else if (!signupGmailPattern.test(value)) {
            message = "Please enter a valid email address.";
        }

        setSignupError(emailInput, emailError, message);
        return message === "";
    }

    function checkNewUsername() {
        var value = newUsernameInput.value.trim();
        var message = "";

        if (value === "") {
            message = "Please create a username.";
        } else if (!signupUsernamePattern.test(value)) {
            message = "Username must be 3–50 letters, numbers, dots, _ or -.";
        }

        setSignupError(newUsernameInput, newUsernameError, message);
        return message === "";
    }

    function checkNewPassword() {
        var value = newPasswordInput.value;
        var message = "";

        if (value === "") {
            message = "Please create a password.";
        } else if (value.length < 8) {
            message = "Password must contain at least 8 characters.";
        }

        setSignupError(newPasswordInput, newPasswordError, message);
        return message === "";
    }

    function checkConfirmPassword() {
        var value = confirmInput.value;
        var message = "";

        if (value === "") {
            message = "Please enter your password again.";
        } else if (value !== newPasswordInput.value) {
            message = "The two passwords do not match.";
        }

        setSignupError(confirmInput, confirmError, message);
        return message === "";
    }

    signupForm.addEventListener("submit", function (event) {
        var nameIsValid = checkName();
        var emailIsValid = checkEmail();
        var usernameIsValid = checkNewUsername();
        var passwordIsValid = checkNewPassword();
        var confirmIsValid = checkConfirmPassword();

        if (!nameIsValid || !emailIsValid || !usernameIsValid || !passwordIsValid || !confirmIsValid) {
            // Stop submission only if validation fails
            event.preventDefault();
            signupStatus.className = "form-status error";
            signupStatus.textContent = "Please correct the highlighted fields.";

            if (!nameIsValid) {
                nameInput.focus();
            } else if (!emailIsValid) {
                emailInput.focus();
            } else if (!usernameIsValid) {
                newUsernameInput.focus();
            } else if (!passwordIsValid) {
                newPasswordInput.focus();
            } else {
                confirmInput.focus();
            }
        } else {
            // Form is valid: allow submission to Django server
            signupStatus.className = "form-status success";
            signupStatus.textContent = "Creating account...";
        }
    });

    // Check a field again when the user types in it.
    nameInput.addEventListener("input", function () {
        if (nameInput.getAttribute("aria-invalid") === "true") {
            checkName();
        }
    });

    emailInput.addEventListener("input", function () {
        if (emailInput.getAttribute("aria-invalid") === "true") {
            checkEmail();
        }
    });

    newUsernameInput.addEventListener("input", function () {
        if (newUsernameInput.getAttribute("aria-invalid") === "true") {
            checkNewUsername();
        }
    });

    newPasswordInput.addEventListener("input", function () {
        if (newPasswordInput.getAttribute("aria-invalid") === "true") {
            checkNewPassword();
        }
        if (confirmInput.getAttribute("aria-invalid") === "true") {
            checkConfirmPassword();
        }
    });

    confirmInput.addEventListener("input", function () {
        if (confirmInput.getAttribute("aria-invalid") === "true") {
            checkConfirmPassword();
        }
    });
}