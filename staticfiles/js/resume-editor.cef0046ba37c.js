document.querySelectorAll(".resume-section[data-formset]").forEach((section) => {
    const items = section.querySelector(".formset-items");
    const template = section.querySelector(".empty-form-template");
    const addButton = section.querySelector(".add-form");
    const totalForms = section.querySelector('input[name$="-TOTAL_FORMS"]');

    if (!items || !template || !addButton || !totalForms) {
        return;
    }

    const bindDeleteCheckboxes = (container) => {
        container.querySelectorAll('input[name$="-DELETE"]').forEach((checkbox) => {
            const item = checkbox.closest(".formset-item");
            if (!item) {
                return;
            }
            checkbox.addEventListener("change", () => {
                item.hidden = checkbox.checked;
            });
        });

        const declarationToggle = document.querySelector(
            'input[name="declaration_enabled"]'
        );
        const declarationDetails = document.querySelector(".declaration-details");

        if (declarationToggle && declarationDetails) {
            declarationToggle.addEventListener("change", () => {
                declarationDetails.hidden = !declarationToggle.checked;
            });
        }
    };

    bindDeleteCheckboxes(items);

    addButton.addEventListener("click", () => {
        const index = Number(totalForms.value);
        const emptyFormHtml = template.innerHTML.replace(
            /__prefix__/g,
            String(index)
        );
        items.insertAdjacentHTML("beforeend", emptyFormHtml);
        totalForms.value = String(index + 1);
        bindDeleteCheckboxes(items);
    });
});
