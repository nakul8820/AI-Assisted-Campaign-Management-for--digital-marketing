/**
 * API Integration Module
 * Handles communications with the FastAPI backend (running at http://localhost:8000).
 * All requests are authorized using the PoC API Key header.
 */

const API_BASE_URL = 'http://localhost:8000';
const API_KEY = 'poc-key-2024';

const headers = {
  'Content-Type': 'application/json',
  'X-API-Key': API_KEY
};

/**
 * Helper to handle fetch responses and handle JSON/exceptions consistently.
 */
async function request(path, options = {}) {
  const url = `${API_BASE_URL}${path}`;
  const fetchOptions = {
    cache: 'no-store', // Prevent browser from caching API responses (fixes the refresh bug)
    ...options,
    headers: {
      ...headers,
      ...options.headers
    }
  };

  try {
    const response = await fetch(url, fetchOptions);
    
    // For 204 No Content response
    if (response.status === 204) {
      return null;
    }

    const data = await response.json();
    if (!response.ok) {
      const err = new Error(typeof data.detail === 'string' ? data.detail : `Request failed with status ${response.status}`);
      err.status = response.status;
      err.detail = data.detail;
      throw err;
    }
    return data;
  } catch (error) {
    console.error(`API Error on ${options.method || 'GET'} ${path}:`, error);
    throw error;
  }
}

const API = {
  // --- AGENCY ---
  agency: {
    getClients: (filters = {}) => {
      const query = new URLSearchParams(filters).toString();
      return request(`/clients${query ? '?' + query : ''}`);
    },
    getAccountManagers: () => request('/account-managers')
  },

  // --- BRANDS ---
  brands: {
    list: () => request('/brands'),
    get: (brandId) => request(`/brands/${brandId}`),
    create: (data) => request('/brands', {
      method: 'POST',
      body: JSON.stringify(data)
    }),
    generateDescription: (data) => request('/brands/generate-description', {
      method: 'POST',
      body: JSON.stringify(data)
    }),
    update: (brandId, data) => request(`/brands/${brandId}`, {
      method: 'PUT',
      body: JSON.stringify(data)
    }),
    getSummary: (brandId) => request(`/brands/${brandId}/summary`),
    regenerateSummary: (brandId) => request(`/brands/${brandId}/regenerate-summary`, {
      method: 'POST'
    }),
    getIndustryTemplate: (brandId) => request(`/brands/${brandId}/industry-template`, {
      method: 'POST'
    })
  },

  // --- BRAND KEY DATES ---
  brandKeyDates: {
    get: (brandId) => request(`/brands/${brandId}/key-dates`),
    // .list() is an alias for .get() — calendar.js uses this signature
    list: (brandId, month) => request(`/brands/${brandId}/key-dates`),
    create: (brandId, data) => request(`/brands/${brandId}/key-dates`, {
      method: 'POST',
      body: JSON.stringify(data)
    }),
    delete: (brandId, dateId) => request(`/brands/${brandId}/key-dates/${dateId}`, {
      method: 'DELETE'
    })
  },

  // --- CALENDARS ---
  calendar: {
    generate: (data) => request('/calendar/generate', {
      method: 'POST',
      body: JSON.stringify(data)
    }),
    regenerate: (calendarId, data) => request(`/calendar/${calendarId}/regenerate`, {
      method: 'POST',
      body: JSON.stringify(data)
    }),
    get: (calendarId) => request(`/calendar/${calendarId}`),
    getForMonth: (brandId, year, month) => request(`/calendar/brand/${brandId}/${year}/${month}`),
    listForBrand: (brandId) => request(`/calendar/brand/${brandId}`),
    delete: (calendarId) => request(`/calendar/${calendarId}`, {
      method: 'DELETE'
    }),
    listPosts: (calendarId, filters = {}) => {
      const query = new URLSearchParams(filters).toString();
      return request(`/calendar/${calendarId}/posts?${query}`);
    },
    reschedulePost: (postId, newDate, newTime = null) => request(`/calendar/posts/${postId}/reschedule`, {
      method: 'PUT',
      body: JSON.stringify({ new_date: newDate, new_time: newTime })
    }),
    regeneratePostIdea: (postId, instruction = null) => request(`/calendar/posts/${postId}/regenerate`, {
      method: 'POST',
      body: JSON.stringify({ instruction })
    })
  },

  // --- CAMPAIGNS ---
  campaigns: {
    generate: (data) => request('/campaigns/generate', {
      method: 'POST',
      body: JSON.stringify(data)
    }),
    listForBrand: (brandId) => request(`/campaigns/brand/${brandId}`),
    getActive: () => request('/campaigns/active'),
    get: (campaignId) => request(`/campaigns/${campaignId}`),
    delete: (campaignId) => request(`/campaigns/${campaignId}`, { method: 'DELETE' }),
    getPostsForCampaign: (brandId, campaignId) =>
      request(`/posts/${brandId}?campaign_id=${campaignId}`)
  },

  // --- CAPTIONS ---
  captions: {
    generate: (postId, forceRegenerate = false, creativityLevel = 0) => request('/captions/generate', {
      method: 'POST',
      body: JSON.stringify({ post_id: postId, force_regenerate: forceRegenerate, creativity_level: creativityLevel })
    }),
    refine: (postId, instruction, creativityLevel = 0) => request('/captions/refine', {
      method: 'POST',
      body: JSON.stringify({ post_id: postId, instruction, creativity_level: creativityLevel })
    }),
    batchGenerate: (calendarId, platformFilter = null, overwriteExisting = false) => request('/captions/batch-generate', {
      method: 'POST',
      body: JSON.stringify({
        calendar_id: calendarId,
        platform_filter: platformFilter,
        overwrite_existing: overwriteExisting
      })
    }),
    getForPost: (postId) => request(`/captions/post/${postId}`),
    analysePatterns: (brandId) => request(`/captions/analyse-patterns/${brandId}`, {
      method: 'POST'
    }),
    getEditHistory: (postId) => request(`/captions/edit-history/${postId}`)
  },

  // --- FESTIVALS ---
  festivals: {
    list: (year, month, industry, state) => {
      const params = new URLSearchParams();
      // Pass industry/state only if they are real values (not 'ALL' placeholder)
      if (industry && industry !== 'ALL') params.append('industry', industry);
      if (state) params.append('state', state);
      return request(`/festivals/month/${year}/${month}?${params.toString()}`);
    }
  },

  // --- POSTS (WORKFLOW) ---
  posts: {
    getApprovalQueue: (brandId) => request(`/posts/${brandId}/queue`),
    getPosts: (brandId, filters = {}) => {
      const query = new URLSearchParams(filters).toString();
      return request(`/posts/${brandId}?${query}`);
    },
    approve: (postId, notes = null) => request(`/posts/${postId}/approve`, {
      method: 'POST',
      body: JSON.stringify({ notes })
    }),
    reject: (postId, notes = null) => request(`/posts/${postId}/reject`, {
      method: 'POST',
      body: JSON.stringify({ notes })
    }),
    edit: (postId, updateData) => request(`/posts/${postId}/edit`, {
      method: 'PUT',
      body: JSON.stringify(updateData)
    }),
    requestChanges: (postId, changesRequested) => request(`/posts/${postId}/request-changes`, {
      method: 'POST',
      body: JSON.stringify({ changes_requested: changesRequested })
    }),
    bulkApprove: (brandId, postIds) => request(`/posts/${brandId}/bulk-approve`, {
      method: 'POST',
      body: JSON.stringify({ post_ids: postIds })
    }),
    getHistory: (postId) => request(`/posts/${postId}/history`),
    createManual: (brandId, payload) => request(`/posts/${brandId}/manual-post`, {
      method: 'POST',
      body: JSON.stringify(payload)
    }),
    suggestCreativeBrief: (postId, payload) => request(`/posts/${postId}/suggest-creative`, {
      method: 'POST',
      body: JSON.stringify(payload)
    }),
    delete: (postId) => request(`/posts/${postId}`, {
      method: 'DELETE'
    })
  },

  // --- BRAND MONTHLY CONTEXT ---
  brandContext: {
    /** Returns null (not throws) when no context exists yet (404). */
    get: async (brandId, year, month) => {
      try {
        return await request(`/brand-context/${brandId}/${year}/${month}`);
      } catch (err) {
        if (err.message && (err.message.includes('404') || err.message.includes('No context'))) {
          return null;
        }
        throw err;
      }
    },
    upsert: (brandId, year, month, data) => request(`/brand-context/${brandId}/${year}/${month}`, {
      method: 'POST',
      body: JSON.stringify(data)
    }),
    history: (brandId, year, month) => request(`/brand-context/${brandId}/${year}/${month}/history`),
    generatePosts: (brandId, year, month, contextId, creativityLevel = 0) => request(`/brand-context/${brandId}/${year}/${month}/${contextId}/generate?creativity_level=${creativityLevel}`, {
      method: 'POST'
    })
  }
};

window.API = API;
