const resumeForm = document.querySelector(".resume-editor-form");
const resumeSections = Array.from(
    document.querySelectorAll("[data-resume-step]")
);
const stepLabels = Array.from(
    document.querySelectorAll("[data-step-label]")
);
const previousStepButton = document.querySelector(".resume-step-prev");
const nextStepButton = document.querySelector(".resume-step-next");
const submitResumeButton = document.querySelector(".resume-submit");
let currentResumeStep = 1;

const setResumeStep = (step) => {
    currentResumeStep = step;
    resumeSections.forEach((section) => {
        section.hidden = Number(section.dataset.resumeStep) !== step;
    });
    stepLabels.forEach((label) => {
        label.classList.toggle(
            "is-active",
            Number(label.dataset.stepLabel) === step
        );
    });
    if (previousStepButton) {
        previousStepButton.hidden = step === 1;
    }
    if (nextStepButton) {
        nextStepButton.hidden = step === 4;
    }
    if (submitResumeButton) {
        submitResumeButton.hidden = step !== 4;
    }
};

const validateResumeStep = () => {
    const invalidFields = resumeSections
        .filter(
            (section) => Number(section.dataset.resumeStep) === currentResumeStep
        )
        .flatMap((section) => Array.from(section.querySelectorAll(
            "input, select, textarea"
        )))
        .filter((field) => !field.disabled && !field.checkValidity());

    if (invalidFields.length === 0) {
        return true;
    }
    invalidFields[0].reportValidity();
    return false;
};

if (resumeForm && resumeSections.length > 0) {
    setResumeStep(1);

    if (previousStepButton) {
        previousStepButton.addEventListener("click", () => {
            setResumeStep(Math.max(1, currentResumeStep - 1));
        });
    }
    if (nextStepButton) {
        nextStepButton.addEventListener("click", () => {
            if (validateResumeStep()) {
                setResumeStep(Math.min(4, currentResumeStep + 1));
            }
        });
    }
    resumeForm.addEventListener("submit", (event) => {
        const invalidField = Array.from(
            resumeForm.querySelectorAll("input, select, textarea")
        ).find((field) => !field.disabled && !field.checkValidity());

        if (!invalidField) {
            return;
        }

        event.preventDefault();
        const invalidSection = invalidField.closest("[data-resume-step]");
        if (invalidSection) {
            setResumeStep(Number(invalidSection.dataset.resumeStep));
        }
        invalidField.reportValidity();
    });
}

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
