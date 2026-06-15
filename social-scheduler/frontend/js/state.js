/**
 * Global State Manager
 * Employs a simple pub/sub pattern to sync state changes across UI panels,
 * and handles UI alerts/toasts dynamically.
 */

class StateManager {
  constructor() {
    this.state = {
      brands: [],
      currentBrand: null,
      currentCalendar: null,
      posts: [],
      filters: {
        platform: null,
        status: null,
        pillar: null
      }
    };
    
    this.listeners = {
      brands: [],
      currentBrand: [],
      currentCalendar: [],
      posts: [],
      filters: []
    };
  }

  // --- PUB/SUB ENGINE ---

  subscribe(key, callback) {
    if (this.listeners[key]) {
      this.listeners[key].push(callback);
    }
    // Return unsubscribe function
    return () => {
      this.listeners[key] = this.listeners[key].filter(cb => cb !== callback);
    };
  }

  notify(key) {
    if (this.listeners[key]) {
      this.listeners[key].forEach(callback => {
        try {
          callback(this.state[key]);
        } catch (e) {
          console.error(`Error in listener for state "${key}":`, e);
        }
      });
    }
  }

  // --- ACTIONS ---

  setBrands(brands) {
    this.state.brands = brands;
    this.notify('brands');
  }

  setCurrentBrand(brand) {
    this.state.currentBrand = brand;
    if (brand) {
      localStorage.setItem('selected_brand_id', brand.id);
    } else {
      localStorage.removeItem('selected_brand_id');
    }
    this.notify('currentBrand');
  }

  setCurrentCalendar(calendar) {
    this.state.currentCalendar = calendar;
    if (calendar && calendar.posts) {
      this.setPosts(calendar.posts);
    } else {
      this.setPosts([]);
    }
    this.notify('currentCalendar');
  }

  setPosts(posts) {
    this.state.posts = posts;
    this.notify('posts');
  }

  setFilter(filterKey, value) {
    this.state.filters = {
      ...this.state.filters,
      [filterKey]: value
    };
    this.notify('filters');
  }

  resetFilters() {
    this.state.filters = {
      platform: null,
      status: null,
      pillar: null
    };
    this.notify('filters');
  }

  // --- TOAST NOTIFICATIONS ---

  showToast(message, type = 'info') {
    // Check if container exists or create it
    let container = document.querySelector('.toast-container');
    if (!container) {
      container = document.createElement('div');
      container.className = 'toast-container';
      document.body.appendChild(container);
    }

    // Create Toast element
    const toast = document.createElement('div');
    toast.className = `toast toast-${type}`;
    
    // Choose icon / symbol based on type
    let symbol = 'ℹ️';
    if (type === 'success') symbol = '✅';
    if (type === 'error') symbol = '❌';
    if (type === 'warning') symbol = '⚠️';

    toast.innerHTML = `
      <span class="toast-icon">${symbol}</span>
      <span class="toast-message">${message}</span>
    `;

    container.appendChild(toast);

    // Auto-remove toast after 4 seconds
    setTimeout(() => {
      toast.style.opacity = '0';
      toast.style.transform = 'translateY(12px)';
      toast.style.transition = 'opacity 0.25s ease, transform 0.25s ease';
      setTimeout(() => {
        toast.remove();
        // Remove container if no toasts left
        if (container.children.length === 0) {
          container.remove();
        }
      }, 250);
    }, 4000);
  }
}

// Instantiate and expose globally
window.AppStore = new StateManager();
