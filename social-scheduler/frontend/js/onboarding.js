/**
 * Onboarding Wizard Javascript
 * Handles wizard step navigation, range slider indicators, dynamic chip inputs,
 * form validation, and Brand creation API integration.
 */

document.addEventListener('DOMContentLoaded', () => {
  let currentStep = 1;
  const totalSteps = 4;

  // DOM Elements
  const prevBtn = document.getElementById('prev-btn');
  const nextBtn = document.getElementById('next-btn');
  const form = document.getElementById('onboarding-form');

  // Sliders list
  const sliders = [
    { input: 'voice-formality', display: 'val-formality' },
    { input: 'voice-humor', display: 'val-humor' },
    { input: 'voice-boldness', display: 'val-boldness' },
    { input: 'voice-emotionality', display: 'val-emotionality' },
    { input: 'voice-edu-ent', display: 'val-edu-ent' },
    { input: 'voice-loc-asp', display: 'val-loc-asp' }
  ];

  // Initialize Sliders current indicators
  sliders.forEach(sl => {
    const sliderEl = document.getElementById(sl.input);
    const displayEl = document.getElementById(sl.display);
    if (sliderEl && displayEl) {
      sliderEl.addEventListener('input', (e) => {
        displayEl.textContent = e.target.value;
      });
    }
  });

  // --- REUSABLE TAG INPUT CHIPS CONTROLLER ---
  function setupTagInput(wrapperId, inputId) {
    const wrapper = document.getElementById(wrapperId);
    const input = document.getElementById(inputId);
    const tags = [];

    function renderTags() {
      // Clear previous chips (keep the input element at the end)
      const chips = wrapper.querySelectorAll('.tag-chip');
      chips.forEach(c => c.remove());

      tags.forEach((tag, index) => {
        const chip = document.createElement('div');
        chip.className = 'tag-chip';
        chip.innerHTML = `
          <span>${escapeHtml(tag)}</span>
          <button type="button" data-index="${index}">&times;</button>
        `;
        wrapper.insertBefore(chip, input);
      });
    }

    function addTag(value) {
      const trimmed = value.trim().replace(/,/g, '');
      if (trimmed && !tags.includes(trimmed)) {
        tags.push(trimmed);
        renderTags();
      }
      input.value = '';
    }

    input.addEventListener('keydown', (e) => {
      if (e.key === 'Enter' || e.key === ',') {
        e.preventDefault();
        addTag(input.value);
      } else if (e.key === 'Backspace' && !input.value && tags.length > 0) {
        tags.pop();
        renderTags();
      }
    });

    input.addEventListener('blur', () => {
      addTag(input.value);
    });

    wrapper.addEventListener('click', (e) => {
      if (e.target.tagName === 'BUTTON') {
        const index = parseInt(e.target.getAttribute('data-index'), 10);
        tags.splice(index, 1);
        renderTags();
      } else {
        input.focus();
      }
    });

    return {
      getTags: () => tags
    };
  }

  // Bind tags controllers
  const adjectivesController = setupTagInput('adjectives-tags-wrapper', 'adjectives-tag-input');
  const avoidWordsController = setupTagInput('avoid-tags-wrapper', 'avoid-tag-input');
  const phrasesAlwaysController = setupTagInput('phrases-tags-wrapper', 'phrases-tag-input');
  const competitorsController = setupTagInput('competitors-tags-wrapper', 'competitors-tag-input');

  // --- STEP VALIDATION AND TRANSITION ---
  function validateCurrentStep() {
    if (currentStep === 1) {
      const name = document.getElementById('brand-name');
      const industry = document.getElementById('brand-industry');
      const city = document.getElementById('brand-city');
      const state = document.getElementById('brand-state');

      if (!name.value.trim()) {
        name.reportValidity();
        return false;
      }
      if (!industry.value) {
        industry.reportValidity();
        return false;
      }
      if (!city.value.trim()) {
        city.reportValidity();
        return false;
      }
      if (!state.value.trim()) {
        state.reportValidity();
        return false;
      }
    }
    return true;
  }

  function updateWizardUI() {
    // Hide all steps, show active step
    for (let i = 1; i <= totalSteps; i++) {
      const card = document.getElementById(`wizard-step-${i}`);
      const node = document.getElementById(`step-node-${i}`);
      
      if (i === currentStep) {
        card.classList.add('active');
        node.classList.add('active');
        node.classList.remove('completed');
      } else {
        card.classList.remove('active');
        if (i < currentStep) {
          node.classList.add('completed');
          node.classList.remove('active');
        } else {
          node.classList.remove('completed', 'active');
        }
      }
    }

    // Update progress bar width
    const progressPercent = ((currentStep - 1) / (totalSteps - 1)) * 80; // keep spacing margin
    document.getElementById('stepper-progress').style.width = `${progressPercent}%`;

    // Buttons actions text
    if (currentStep === 1) {
      prevBtn.style.visibility = 'hidden';
    } else {
      prevBtn.style.visibility = 'visible';
    }

    if (currentStep === totalSteps) {
      nextBtn.innerHTML = `
        Create Brand Profile
        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">
          <polyline points="20 6 9 17 4 12"></polyline>
        </svg>
      `;
    } else {
      nextBtn.innerHTML = `
        Next
        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <line x1="5" y1="12" x2="19" y2="12"></line>
          <polyline points="12 5 19 12 12 19"></polyline>
        </svg>
      `;
    }
  }

  function populateReviewScreen() {
    document.getElementById('review-brand-name').textContent = document.getElementById('brand-name').value;
    document.getElementById('review-brand-industry').textContent = document.getElementById('brand-industry').value;
    document.getElementById('review-brand-location').textContent = `${document.getElementById('brand-city').value}, ${document.getElementById('brand-state').value}`;
    
    const adjectives = adjectivesController.getTags();
    document.getElementById('review-brand-adjectives').textContent = adjectives.length > 0 ? adjectives.join(', ') : 'None specified';
  }

  // --- BUTTON EVENT LISTENERS ---

  nextBtn.addEventListener('click', async () => {
    if (!validateCurrentStep()) {
      return;
    }

    if (currentStep < totalSteps) {
      currentStep++;
      if (currentStep === totalSteps) {
        populateReviewScreen();
      }
      updateWizardUI();
      window.scrollTo(0, 0);
    } else {
      // Submit form
      await submitBrandOnboarding();
    }
  });

  prevBtn.addEventListener('click', () => {
    if (currentStep > 1) {
      currentStep--;
      updateWizardUI();
      window.scrollTo(0, 0);
    }
  });

  // --- DESCRIPTION GENERATION ---
  const autoGenDescBtn = document.getElementById('auto-gen-desc-btn');
  if (autoGenDescBtn) {
    autoGenDescBtn.addEventListener('click', async () => {
      const name = document.getElementById('brand-name').value.trim();
      const industry = document.getElementById('brand-industry').value;
      const city = document.getElementById('brand-city').value.trim();
      const state = document.getElementById('brand-state').value.trim();

      if (!name || !industry || !city || !state) {
        alert("Please fill in Brand Name, Industry, City, and State first.");
        return;
      }

      autoGenDescBtn.textContent = 'Generating...';
      autoGenDescBtn.disabled = true;

      try {
        const response = await API.brands.generateDescription({ name, industry, city, state });
        document.getElementById('brand-description').value = response.description;
      } catch (err) {
        console.error("Failed to generate description", err);
        alert("Failed to generate description. Please try again.");
      }

      autoGenDescBtn.textContent = 'Auto-Generate with AI';
      autoGenDescBtn.disabled = false;
    });
  }

  // --- SUBMISSION CONTROLLER ---
  async function submitBrandOnboarding() {
    nextBtn.disabled = true;
    nextBtn.innerHTML = 'Creating Brand... <span class="spinner"></span>';

    // Build payload mapping
    const payload = {
      name: document.getElementById('brand-name').value.trim(),
      industry: document.getElementById('brand-industry').value,
      city: document.getElementById('brand-city').value.trim(),
      state: document.getElementById('brand-state').value.trim(),
      
      // Optional Identity parameters
      website: document.getElementById('brand-website').value.trim() || null,
      size: document.getElementById('brand-size').value || null,
      description: document.getElementById('brand-description') ? document.getElementById('brand-description').value.trim() : null,
      tagline: document.getElementById('brand-tagline').value.trim() || null,

      // Target Persona
      audience_ideal_customer: document.getElementById('brand-ideal-customer').value.trim() || null,
      audience_age_range: document.getElementById('brand-audience-age').value || null,
      audience_gender_skew: document.getElementById('brand-audience-gender').value || null,
      audience_income_level: document.getElementById('brand-audience-income').value || null,
      audience_location_scope: document.getElementById('brand-audience-location').value || null,
      audience_primary_language: document.getElementById('brand-lang-primary').value.trim() || null,
      audience_secondary_language: document.getElementById('brand-lang-secondary').value.trim() || null,

      // Voice Slider metrics
      voice_formality: parseInt(document.getElementById('voice-formality').value, 10),
      voice_humor: parseInt(document.getElementById('voice-humor').value, 10),
      voice_boldness: parseInt(document.getElementById('voice-boldness').value, 10),
      voice_emotionality: parseInt(document.getElementById('voice-emotionality').value, 10),
      voice_educational_entertaining: parseInt(document.getElementById('voice-edu-ent').value, 10),
      voice_local_aspirational: parseInt(document.getElementById('voice-loc-asp').value, 10),

      // Tags Arrays
      voice_adjectives: adjectivesController.getTags(),
      voice_words_never_use: avoidWordsController.getTags(),
      voice_phrases_always_use: phrasesAlwaysController.getTags(),
      competitors_handles: competitorsController.getTags(),
      
      // Competitor content differentiation
      competitors_differentiation: document.getElementById('brand-competitors-diff').value.trim() || null,
      competitors_overused_topics: document.getElementById('brand-competitors-avoid').value.trim() || null
    };

    try {
      const response = await API.brands.create(payload);
      
      AppStore.showToast('Brand profile created successfully! Initializing content pillars...', 'success');
      AppStore.setCurrentBrand(response);
      
      // Show success screen
      document.querySelector('.wizard-actions').style.display = 'none';
      document.querySelector('.stepper').style.display = 'none';
      for (let i = 1; i <= 4; i++) {
        document.getElementById(`wizard-step-${i}`).classList.remove('active');
      }
      document.getElementById('wizard-step-5').classList.add('active');

    } catch (err) {
      console.error(err);
      nextBtn.disabled = false;
      updateWizardUI();
      AppStore.showToast(`Failed to create brand: ${err.message}`, 'error');
    }
  }

  // Helper helper
  function escapeHtml(str) {
    if (!str) return '';
    return str
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#039;");
  }
});
