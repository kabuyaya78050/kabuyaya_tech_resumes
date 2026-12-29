const menuButton = document.querySelector(".nav-toggle");
const navigation = document.querySelector("#primary-navigation");

document.querySelectorAll('input[type="password"]').forEach((input) => {
    if (input.closest(".password-field")) {
        return;
    }

    const wrapper = document.createElement("div");
    wrapper.className = "password-field";
    input.parentNode.insertBefore(wrapper, input);
    wrapper.appendChild(input);

    const toggle = document.createElement("button");
    toggle.type = "button";
    toggle.className = "password-toggle";
    toggle.setAttribute("aria-label", "Afficher le mot de passe");
    toggle.setAttribute("title", "Afficher le mot de passe");
    toggle.textContent = "Afficher";
    wrapper.appendChild(toggle);

    toggle.addEventListener("click", () => {
        const showPassword = input.type === "password";
        input.type = showPassword ? "text" : "password";
        toggle.textContent = showPassword ? "Masquer" : "Afficher";
        toggle.setAttribute(
            "aria-label",
            showPassword
                ? "Masquer le mot de passe"
                : "Afficher le mot de passe"
        );
    });
});

if (menuButton && navigation) {
    const closeMenu = () => {
        navigation.classList.remove("is-open");
        menuButton.setAttribute("aria-expanded", "false");
        menuButton.setAttribute("aria-label", "Ouvrir le menu");
    };

    menuButton.addEventListener("click", () => {
        const isOpen = menuButton.getAttribute("aria-expanded") === "true";
        navigation.classList.toggle("is-open", !isOpen);
        menuButton.setAttribute("aria-expanded", String(!isOpen));
        menuButton.setAttribute(
            "aria-label",
            isOpen ? "Ouvrir le menu" : "Fermer le menu"
        );
    });

    navigation.addEventListener("click", (event) => {
        if (event.target instanceof Element && event.target.closest("a")) {
            closeMenu();
        }
    });

    document.addEventListener("keydown", (event) => {
        if (event.key === "Escape" && menuButton.getAttribute("aria-expanded") === "true") {
            closeMenu();
            menuButton.focus();
        }
    });

    window.addEventListener("resize", () => {
        if (window.innerWidth > 850) {
            closeMenu();
        }
    });
}
