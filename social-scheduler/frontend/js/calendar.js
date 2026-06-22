/**
 * Calendar Page Controller
 * Initializes FullCalendar, binds controls, handles filters, and links modals.
 */

document.addEventListener('DOMContentLoaded', async () => {
  // Check if brand is selected
  const brandId = localStorage.getItem('selected_brand_id');
  if (!brandId) {
    window.location.href = 'index.html';
    return;
  }

  // DOM Elements
  const brandNameTitle = document.getElementById('brand-name-title');
  const brandIndustryLoc = document.getElementById('brand-industry-location');
  const brandLogoLetter = document.getElementById('brand-logo-letter');

  const prevMonthBtn = document.getElementById('prev-month-btn');
  const nextMonthBtn = document.getElementById('next-month-btn');
  const todayBtn = document.getElementById('today-btn');
  const monthYearTitle = document.getElementById('month-year-title');

  const platformFilterWrapper = document.getElementById('platform-filter-wrapper');
  const statusFilterWrapper = document.getElementById('status-filter-wrapper');
  const pillarsDistributionContainer = document.getElementById('pillars-distribution-container');

  const loadingOverlay = document.getElementById('calendar-loading-overlay');
  const loadingStatusText = document.getElementById('loading-status-text');
  const emptyState = document.getElementById('calendar-empty-state');

  // Modals DOM
  const generateModal = document.getElementById('generate-calendar-modal');
  const openGenerateModalBtn = document.getElementById('open-generate-modal-btn');
  const emptyStateGenerateBtn = document.getElementById('empty-state-generate-btn');
  const closeGenerateModal = document.getElementById('close-generate-modal');
  const startGenerationBtn = document.getElementById('start-generation-btn');

  const batchCaptionsBtn = document.getElementById('batch-generate-captions-btn');
  const analyzePatternsBtn = document.getElementById('analyze-edit-patterns-btn');

  // Settings Modal DOM
  const settingsModal = document.getElementById('brand-settings-modal');
  const openSettingsBtn = document.getElementById('open-settings-btn');
  const closeSettingsModal = document.getElementById('close-settings-modal');
  const settingsTabs = document.querySelectorAll('.settings-tabs .tab-btn');
  const saveProfileBtn = document.getElementById('save-profile-btn');
  const saveKeyDateBtn = document.getElementById('save-key-date-btn');
  const keyDatesList = document.getElementById('key-dates-list');

  let calendarInstance = null;
  let activeMonth = new Date().getMonth() + 1; // 1-12
  let activeYear = new Date().getFullYear();

  // Multi-select state
  let isSelectionMode = false;
  let selectedTargetDates = [];

  // Global active campaigns array to check campaign_type for highlighting
  let allCampaigns = [];

  // --- MONTHLY CONTEXT DRAWER ---
  const openContextBtn = document.getElementById('open-context-btn');
  const closeContextBtn = document.getElementById('close-context-btn');
  const contextDrawer = document.getElementById('context-drawer');
  const contextOverlay = document.getElementById('context-drawer-overlay');
  const contextBtnLabel = document.getElementById('context-btn-label');

  async function loadContextButton(year, month) {
    const contexts = await API.brandContext.get(brandId, year, month);
    if (contexts && contexts.length > 0) {
      const mNames = ['', 'Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
      contextBtnLabel.textContent = `${mNames[month]} Contexts (${contexts.length})`;
      openContextBtn.style.borderColor = 'var(--green)';
      openContextBtn.style.color = 'var(--green)';
    } else {
      contextBtnLabel.textContent = 'Add Context';
      openContextBtn.style.borderColor = '';
      openContextBtn.style.color = '';
    }
  }

  function openContextDrawer() {
    contextDrawer.style.right = '0';
    contextOverlay.style.display = 'block';
    loadContextForm();
  }

  function closeContextDrawer() {
    contextDrawer.style.right = '-440px';
    contextOverlay.style.display = 'none';
  }

  async function loadContextForm() {
    const mNames = ['', 'January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];
    document.getElementById('context-drawer-subtitle').textContent =
      `${mNames[activeMonth]} ${activeYear} context for AI calendar generation`;

    const contexts = await API.brandContext.get(brandId, activeYear, activeMonth);
    const ctxListEl = document.getElementById('ctx-list');

    if (!contexts || contexts.length === 0) {
      ctxListEl.innerHTML = '<p style="font-size:12px; color:var(--text-faint);">No contexts added for this month yet.</p>';
    } else {
      ctxListEl.innerHTML = contexts.map(ctx => `
        <div style="background:var(--bg); border:1px solid var(--border); border-radius:var(--radius); padding:var(--space-sm) var(--space-md); font-size:12px;">
          <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:4px;">
            <strong style="color:var(--text);">Context ${ctx.sequence_number}</strong>
            <div style="display:flex; align-items:center; gap:8px;">
              <div style="display:flex; align-items:center; gap:4px;">
                <label for="ctx-creativity-${ctx.id}" style="font-size:10px; color:var(--text-faint);">Creativity (<span id="ctx-creativity-val-${ctx.id}">0</span>)</label>
                <input type="range" id="ctx-creativity-${ctx.id}" min="0" max="5" value="0" style="width:40px; height:2px; accent-color:var(--accent);" oninput="document.getElementById('ctx-creativity-val-${ctx.id}').textContent=this.value">
              </div>
              <button class="btn btn-sm btn-primary" onclick="generateContextPosts('${ctx.id}')" style="font-size:10px; padding:2px 8px;">Generate Posts</button>
            </div>
          </div>
          ${ctx.campaign_name ? `<div><strong>Campaign:</strong> ${escapeHtml(ctx.campaign_name)}</div>` : ''}
          ${ctx.highlights ? `<div><strong>Highlights:</strong> ${escapeHtml(ctx.highlights)}</div>` : ''}
          <div style="color:var(--text-faint); margin-top:4px;">Target posts: ${ctx.max_posts_about_this}</div>
        </div>
      `).join('');
    }

    // Clear form for new context
    document.getElementById('ctx-highlights').value = '';
    document.getElementById('ctx-campaign-name').value = '';
    document.getElementById('ctx-campaign-desc').value = '';
    document.getElementById('ctx-max-posts').value = 2;
    document.getElementById('ctx-max-posts-display').textContent = 2;
    document.getElementById('ctx-note').value = '';
  }

  window.generateContextPosts = async function (contextId) {
    AppStore.showToast('Generating posts for context...', 'info');
    const creativityVal = parseInt(document.getElementById(`ctx-creativity-${contextId}`).value, 10) || 0;
    try {
      await API.brandContext.generatePosts(brandId, activeYear, activeMonth, contextId, creativityVal);
      AppStore.showToast('Successfully generated and added context posts!', 'success');
      await loadMonthlyCalendar(activeYear, activeMonth);
      if (calendarInstance) calendarInstance.refetchEvents();
      closeContextDrawer();
    } catch (err) {
      AppStore.showToast('Failed to list clients: ' + err.message, 'error');
    }
  }

  // --- UTILITIES & DRAWER LOGIC ---

  // Palette of vibrant colors for different campaigns
  const CAMPAIGN_COLORS = [
    '#facc15', // Gold/Yellow (default)
    '#60a5fa', // Blue
    '#f472b6', // Pink
    '#34d399', // Emerald
    '#a78bfa', // Purple
    '#fb923c', // Orange
    '#2dd4bf', // Teal
    '#f87171', // Red
  ];

  window.getCampaignColor = function(campaignId) {
    if (!campaignId) return CAMPAIGN_COLORS[0];
    // Simple hash of UUID string to pick a color
    let hash = 0;
    for (let i = 0; i < campaignId.length; i++) {
      hash = campaignId.charCodeAt(i) + ((hash << 5) - hash);
    }
    const index = Math.abs(hash) % CAMPAIGN_COLORS.length;
    return CAMPAIGN_COLORS[index];
  };

  window.hexToRgba = function(hex, alpha) {
    let c;
    if(/^#([A-Fa-f0-9]{3}){1,2}$/.test(hex)){
      c= hex.substring(1).split('');
      if(c.length== 3){
        c= [c[0], c[0], c[1], c[1], c[2], c[2]];
      }
      c= '0x'+c.join('');
      return `rgba(${[(c>>16)&255, (c>>8)&255, c&255].join(',')},${alpha})`;
    }
    // fallback
    return `rgba(255, 215, 0, ${alpha})`;
  };

  // Window functions for the HTML buttons
  window.openCampaignDrawer = async function(campaignId) {
    const drawer = document.getElementById('campaign-detail-drawer');
    const overlay = document.getElementById('campaign-drawer-overlay');
    
    // Find campaign data
    const campaign = allCampaigns.find(c => c.id === campaignId);
    if (!campaign) return;

    // Set styling and metadata
    const color = getCampaignColor(campaign.id);
    document.getElementById('campaign-drawer-color-dot').style.backgroundColor = color;
    document.getElementById('campaign-drawer-name').textContent = campaign.name;
    const typeStr = campaign.campaign_type ? campaign.campaign_type.replace('_', ' ') : 'Campaign';
    document.getElementById('campaign-drawer-meta').innerHTML = `Type: <strong>${typeStr}</strong> &nbsp;•&nbsp; Launch: <strong>${campaign.launch_date}</strong>`;
    
    // Stats pills
    const statsContainer = document.getElementById('campaign-drawer-stats');
    statsContainer.innerHTML = '';
    if (campaign.goals && campaign.goals.length > 0) {
      campaign.goals.forEach(g => {
        statsContainer.innerHTML += `<span style="font-size:10px; background:var(--surface2); border:1px solid var(--border); padding:2px 6px; border-radius:10px; color:var(--text-muted);">${g}</span>`;
      });
    }

    // Prepare for load
    const postsContainer = document.getElementById('campaign-drawer-posts');
    postsContainer.innerHTML = '<div style="text-align:center; padding:40px 0; color:var(--text-faint); font-size:13px;">Loading posts...</div>';
    
    // Open UI
    overlay.style.display = 'block';
    // small timeout to allow display:block to render before transitioning transform
    setTimeout(() => {
      drawer.style.right = '0px';
    }, 10);

    // Store active campaign ID on the delete button
    document.getElementById('campaign-drawer-delete-btn').dataset.campaignId = campaign.id;

    // Fetch posts
    try {
      const posts = await API.campaigns.getPostsForCampaign(brandId, campaign.id);
      
      if (!posts || posts.length === 0) {
        postsContainer.innerHTML = '<div style="text-align:center; padding:40px 0; color:var(--text-faint); font-size:13px;">No posts found for this campaign.</div>';
        return;
      }

      let postsHtml = '';
      posts.forEach(post => {
        // Platform badge styling
        let platformBadge = `<span style="background:var(--surface2); color:var(--text); border:1px solid var(--border); font-size:10px; padding:2px 6px; border-radius:4px;">${post.platform}</span>`;
        if (post.platform === 'Instagram') platformBadge = `<span style="background:var(--ig-dim); color:var(--ig); border:1px solid var(--ig); font-size:10px; padding:2px 6px; border-radius:4px;">IG</span>`;
        if (post.platform === 'LinkedIn') platformBadge = `<span style="background:var(--li-dim); color:var(--li); border:1px solid var(--li); font-size:10px; padding:2px 6px; border-radius:4px;">IN</span>`;

        // Status badge
        let statusBadge = `<span style="font-size:11px; color:var(--text-muted); text-transform:uppercase;">${post.status}</span>`;
        if (post.status === 'approved') statusBadge = `<span style="font-size:11px; color:var(--green); text-transform:uppercase;">APPROVED</span>`;
        if (post.status === 'scheduled') statusBadge = `<span style="font-size:11px; color:var(--accent); text-transform:uppercase;">SCHEDULED</span>`;

        postsHtml += `
          <div style="background:var(--surface2); border:1px solid var(--border); border-radius:8px; padding:12px; display:flex; flex-direction:column; gap:8px;">
            <div style="display:flex; justify-content:space-between; align-items:center;">
              <div style="display:flex; gap:6px; align-items:center;">
                ${platformBadge}
                <span style="font-size:12px; color:var(--text-muted); font-weight:500;">${post.scheduled_date}</span>
              </div>
              ${statusBadge}
            </div>
            <div style="font-size:13px; color:var(--text); line-height:1.4;">
              ${escapeHtml(post.content_idea || 'No idea specified.')}
            </div>
            <div style="display:flex; gap:6px; margin-top:4px;">
              <button onclick="window.openPostPanelFromDrawer('${post.id}')" style="background:var(--surface3); border:1px solid var(--border); color:var(--text); border-radius:4px; padding:4px 10px; font-size:11px; font-weight:600; cursor:pointer; transition:background 0.15s;">Edit Post</button>
              <button onclick="window.deletePostFromDrawer('${post.id}', '${campaign.id}')" style="background:rgba(239,68,68,0.1); border:1px solid rgba(239,68,68,0.3); color:var(--red); border-radius:4px; padding:4px 10px; font-size:11px; font-weight:600; cursor:pointer; transition:background 0.15s;">Delete Post</button>
            </div>
          </div>
        `;
      });
      postsContainer.innerHTML = postsHtml;

    } catch (err) {
      console.error(err);
      postsContainer.innerHTML = '<div style="text-align:center; padding:40px 0; color:var(--red); font-size:13px;">Error loading posts.</div>';
    }
  };

  window.closeCampaignDrawer = function() {
    const drawer = document.getElementById('campaign-detail-drawer');
    const overlay = document.getElementById('campaign-drawer-overlay');
    drawer.style.right = '-500px';
    setTimeout(() => {
      overlay.style.display = 'none';
    }, 280);
  };

  window.openPostPanelFromDrawer = function(postId) {
    if (window.PostPanel) {
      // Don't close drawer automatically so they can come back to it
      window.PostPanel.open(postId);
    }
  };

  window.deletePostFromDrawer = async function(postId, campaignId) {
    if (!confirm('Are you sure you want to delete this post?')) return;
    
    try {
      await API.posts.delete(postId);
      AppStore.showToast('Post deleted', 'success');
      
      // Refresh the drawer content
      await window.openCampaignDrawer(campaignId);
      
      // Reload calendar to remove the post from the grid
      await loadMonthlyCalendar(activeYear, activeMonth);
    } catch (err) {
      AppStore.showToast('Error deleting post: ' + err.message, 'error');
    }
  };

  window.confirmDeleteCampaign = async function() {
    const btn = document.getElementById('campaign-drawer-delete-btn');
    const campaignId = btn.dataset.campaignId;
    if (!campaignId) return;

    if (!confirm('Are you sure you want to delete this campaign? This will permanently delete ALL posts associated with it.')) {
      return;
    }

    btn.disabled = true;
    btn.textContent = 'Deleting...';

    try {
      await API.campaigns.delete(campaignId);
      AppStore.showToast('Campaign and associated posts deleted successfully', 'success');
      
      // Close drawer
      window.closeCampaignDrawer();
      
      // Reload calendar and sidebar
      await loadMonthlyCalendar(activeYear, activeMonth);
      await loadActiveCampaigns();
    } catch (err) {
      AppStore.showToast('Error deleting campaign: ' + err.message, 'error');
    } finally {
      btn.disabled = false;
      btn.textContent = '🗑 Delete Campaign & All Posts';
    }
  };

  if (openContextBtn) openContextBtn.addEventListener('click', openContextDrawer);
  if (closeContextBtn) closeContextBtn.addEventListener('click', closeContextDrawer);

  // Range slider live display
  document.getElementById('ctx-max-posts').addEventListener('input', (e) => {
    document.getElementById('ctx-max-posts-display').textContent = e.target.value;
  });

  const genCreativityEl = document.getElementById('gen-creativity');
  if (genCreativityEl) {
    genCreativityEl.addEventListener('input', (e) => {
      document.getElementById('gen-creativity-display').textContent = e.target.value;
    });
  }

  // Tab switching
  document.getElementById('ctx-tab-editor').addEventListener('click', () => {
    document.getElementById('ctx-panel-editor').style.display = 'flex';
    document.getElementById('ctx-panel-history').style.display = 'none';
    document.getElementById('ctx-tab-editor').style.borderBottomColor = 'var(--accent)';
    document.getElementById('ctx-tab-editor').style.color = 'var(--accent)';
    document.getElementById('ctx-tab-history').style.borderBottomColor = 'transparent';
    document.getElementById('ctx-tab-history').style.color = 'var(--text-muted)';
  });

  document.getElementById('ctx-tab-history').addEventListener('click', async () => {
    document.getElementById('ctx-panel-editor').style.display = 'none';
    document.getElementById('ctx-panel-history').style.display = 'block';
    document.getElementById('ctx-tab-history').style.borderBottomColor = 'var(--accent)';
    document.getElementById('ctx-tab-history').style.color = 'var(--accent)';
    document.getElementById('ctx-tab-editor').style.borderBottomColor = 'transparent';
    document.getElementById('ctx-tab-editor').style.color = 'var(--text-muted)';

    const list = document.getElementById('ctx-history-list');
    list.innerHTML = '<p style="font-size:12px; color:var(--text-faint);">Loading...</p>';
    try {
      const history = await API.brandContext.history(brandId, activeYear, activeMonth);
      if (!history || history.length === 0) {
        list.innerHTML = '<p style="font-size:12px; color:var(--text-faint);">No history yet. Save context to start tracking.</p>';
        return;
      }
      list.innerHTML = history.map(item => {
        const dt = new Date(item.saved_at);
        const dtStr = dt.toLocaleDateString('en-IN', { day: '2-digit', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' });
        return `<div style="background:var(--bg); border:1px solid var(--border); border-radius:var(--radius); padding:var(--space-sm) var(--space-md); font-size:12px;">
          <div style="display:flex; justify-content:space-between; color:var(--text-muted); font-size:10px; margin-bottom:4px;">
            <span>${escapeHtml(dtStr)}</span>
            ${item.note ? `<em style="color:var(--accent);">${escapeHtml(item.note)}</em>` : ''}
          </div>
          ${item.highlights_snapshot ? `<div style="margin-bottom:3px;"><strong>Highlights:</strong> ${escapeHtml(item.highlights_snapshot)}</div>` : ''}
          ${item.campaign_name_snapshot ? `<div><strong>Campaign:</strong> ${escapeHtml(item.campaign_name_snapshot)}</div>` : ''}
          <div style="color:var(--text-faint); margin-top:3px;">Max posts: ${item.max_posts_about_this_snapshot || 2}</div>
        </div>`;
      }).join('');
    } catch (err) {
      list.innerHTML = '<p style="font-size:12px; color:var(--red);">Failed to load history.</p>';
    }
  });

  // Save context
  document.getElementById('ctx-save-btn').addEventListener('click', async () => {
    const payload = {
      highlights: document.getElementById('ctx-highlights').value.trim() || null,
      campaign_name: document.getElementById('ctx-campaign-name').value.trim() || null,
      campaign_description: document.getElementById('ctx-campaign-desc').value.trim() || null,
      max_posts_about_this: parseInt(document.getElementById('ctx-max-posts').value, 10),
      note: document.getElementById('ctx-note').value.trim() || null,
    };
    const saveBtn = document.getElementById('ctx-save-btn');
    saveBtn.textContent = 'Saving...';
    saveBtn.disabled = true;
    try {
      await API.brandContext.upsert(brandId, activeYear, activeMonth, payload);
      AppStore.showToast('Context added!', 'success');
      await loadContextButton(activeYear, activeMonth);
      await loadContextForm();
    } catch (err) {
      AppStore.showToast('Failed to save context: ' + err.message, 'error');
    } finally {
      saveBtn.textContent = 'Add Context';
      saveBtn.disabled = false;
    }
  });



  // --- INITIALIZATION ---
  try {
    // 1. Fetch Brand Profile Details
    const brand = await API.brands.get(brandId);
    AppStore.setCurrentBrand(brand);

    // Render Brand Meta
    brandNameTitle.textContent = brand.name;
    brandLogoLetter.textContent = brand.name.charAt(0).toUpperCase();
    brandIndustryLoc.innerHTML = `${escapeHtml(brand.industry)} &bull; ${escapeHtml(brand.city)}`;
    updateSidebarProfile(brand);

    // 2. Initialize Calendar view
    initCalendarGrid();

    // 3. Load active calendar
    await loadMonthlyCalendar(activeYear, activeMonth);
    // Fix: force FullCalendar to repaint events added after initial render
    if (calendarInstance) {
      calendarInstance.refetchEvents();
      setTimeout(() => {
        window.dispatchEvent(new Event('resize'));
      }, 150);
    }

    await loadApprovalQueueBadge();
    await loadContextButton(activeYear, activeMonth);

  } catch (err) {
    console.error(err);
    AppStore.showToast('Failed to load brand profile or calendar data.', 'error');
  }


  // --- FULLCALENDAR BUILDER ---
  function initCalendarGrid() {
    const calendarEl = document.getElementById('full-calendar-node');

    calendarInstance = new FullCalendar.Calendar(calendarEl, {
      initialView: 'dayGridMonth',
      initialDate: `${activeYear}-${String(activeMonth).padStart(2, '0')}-01`,
      headerToolbar: false, // Custom toolbar bound programmatically
      editable: true,
      droppable: true,
      eventDisplay: 'block',
      dayMaxEventRows: 4,   // show up to 4 rows; overflow shown as '+X more' popover
      height: '100%',       // fill the container height
      expandRows: true,     // stretch rows to evenly fill the screen so they don't look squashed
      fixedWeekCount: false, // only show weeks that contain days of the current month

      // Custom Event Template Rendering
      eventContent: function (arg) {
        if (arg.event.extendedProps.isHoliday) {
          const isLunar = arg.event.extendedProps.isLunar;
          const mainDiv = document.createElement('div');
          mainDiv.classList.add('fc-holiday-event');

          if (isLunar) {
            // Lunar festival — muted amber style with calendar icon, signals "approximate"
            mainDiv.style.cssText = "padding: 2px 4px; font-size: 11px; color: var(--yellow, #f59e0b); background: rgba(245,158,11,0.1); border-radius: 4px; border: 1px dashed var(--yellow, #f59e0b); margin-bottom: 2px; cursor: pointer; opacity: 0.85;";
          } else {
            // Fixed-date festival — full accent style
            mainDiv.style.cssText = "padding: 2px 4px; font-size: 11px; color: var(--accent); background: var(--accent-dim); border-radius: 4px; border: 1px dashed var(--accent); margin-bottom: 2px; cursor: pointer;";
          }

          // Strip leading emoji prefix (🎉 or 📅 or 📌) before displaying in title
          const displayTitle = arg.event.title.replace(/^[🎉📅📌]\s*/u, '');
          const icon = isLunar ? '📅' : '🎉';
          mainDiv.innerHTML = `
            <div class="fc-holiday-icon">${icon}</div>
            <div class="fc-holiday-details">
              <strong class="fc-holiday-title">${escapeHtml(displayTitle)}</strong>
              <div style="font-size: 10px; color: var(--text-muted);">${escapeHtml(arg.event.extendedProps.suggestion)}</div>
            </div>
          `;
          return { domNodes: [mainDiv] };
        }

        const platform = arg.event.extendedProps.platform || '';
        const priority = arg.event.extendedProps.priority || 'medium';
        const hasCaption = arg.event.extendedProps.has_caption;

        let platformIcon = '📸';
        if (platform.toLowerCase() === 'linkedin') platformIcon = '💼';
        if (platform.toLowerCase() === 'facebook') platformIcon = '👤';

        const isHighlight = arg.event.classNames.includes('campaign-post');
        const campaignColor = arg.event.extendedProps.campaign_color;

        let styleStr = '';
        if (isHighlight && campaignColor) {
          // Apply unique color border and slight gradient for this specific campaign
          styleStr = `border-left: 4px solid ${campaignColor} !important; background-image: linear-gradient(to right, ${hexToRgba(campaignColor, 0.15)}, transparent) !important;`;
        }

        const customHtml = `
          <div class="fc-custom-event" style="${styleStr}">
            <div class="fc-custom-event-header">
              <span>${platformIcon} ${escapeHtml(platform)}</span>
              <span class="priority-dot ${priority.toLowerCase()}" title="${priority} priority"></span>
            </div>
            <div class="fc-custom-event-body" title="${escapeHtml(arg.event.title)}">
              ${escapeHtml(arg.event.title)}
            </div>
          </div>
        `;
        return { html: customHtml };
      },

      // Handle Event Drag-and-Drop (Reschedule)
      eventDrop: async function (info) {
        const postId = info.event.id;
        const newDate = formatDate(info.event.start);
        const newTime = formatTime(info.event.start);

        const parts = newDate.split('-');
        const droppedDate = new Date(parts[0], parts[1] - 1, parts[2]);
        const today = new Date();
        today.setHours(0, 0, 0, 0);
        if (droppedDate < today) {
          info.revert();
          AppStore.showToast('Cannot reschedule posts to past dates.', 'warning');
          return;
        }

        try {
          showLoader('Rescheduling post...');
          const updatedPost = await API.calendar.reschedulePost(postId, newDate, newTime);

          // Update post locally in state
          const posts = [...AppStore.state.posts];
          const index = posts.findIndex(p => p.id === postId);
          if (index !== -1) {
            posts[index] = updatedPost;
            AppStore.setPosts(posts);
          }

          hideLoader();
          AppStore.showToast(`Rescheduled successfully to ${newDate}`, 'success');
        } catch (err) {
          info.revert();
          hideLoader();
          AppStore.showToast(`Failed to reschedule: ${err.message}`, 'error');
        }
      },

      // Handle click on calendar events
      eventClick: function (info) {
        if (info.event.extendedProps.isHoliday) {
          openFestivalModal(info.event);
          return;
        }

        if (window.PostPanel) {
          window.PostPanel.open(info.event.id);
        }
      },

      // Handle click on empty date box
      dateClick: function (info) {
        const parts = info.dateStr.split('-');
        const clickedDate = new Date(parts[0], parts[1] - 1, parts[2]);
        const today = new Date();
        today.setHours(0, 0, 0, 0);
        if (clickedDate < today) {
          AppStore.showToast('Cannot create posts for past dates.', 'warning');
          return;
        }

        if (isSelectionMode) {
          // Toggle date selection
          const dateStr = info.dateStr;
          const idx = selectedTargetDates.indexOf(dateStr);
          if (idx > -1) {
            selectedTargetDates.splice(idx, 1);
            info.dayEl.classList.remove('selected-target-date');
          } else {
            selectedTargetDates.push(dateStr);
            info.dayEl.classList.add('selected-target-date');
          }

          // Update generate button text
          const genBtn = document.getElementById('generate-target-dates-btn');
          const genText = document.getElementById('target-generate-btn-text');
          if (selectedTargetDates.length > 0) {
            genText.textContent = `Generate for ${selectedTargetDates.length} Date${selectedTargetDates.length > 1 ? 's' : ''}`;
            genBtn.style.display = 'flex';
          } else {
            genBtn.style.display = 'none';
          }
        } else {
          // Normal manual post behavior
          const manualModal = document.getElementById('manual-post-modal');
          if (manualModal) {
            document.getElementById('manual-date').value = info.dateStr;
            document.getElementById('manual-idea').value = '';
            manualModal.style.display = 'flex';
          }
        }
      },

      // Set active dates range tracker
      datesSet: function (dateInfo) {
        const title = dateInfo.view.title;
        monthYearTitle.textContent = title;
      }
    });

    calendarInstance.render();
  }

  // --- API DATA LOADER ---
  async function loadMonthlyCalendar(year, month) {
    showLoader('Loading content schedules...');
    emptyState.style.display = 'none';

    try {
      const calendar = await API.calendar.getForMonth(brandId, year, month);
      AppStore.setCurrentCalendar(calendar);
      await loadActiveCampaigns();
    } catch (err) {
      if (err.message.includes('404') || err.message.includes('not found')) {
        // Clear events and show empty state banner (grid remains visible)
        AppStore.setCurrentCalendar(null);
        emptyState.style.display = 'flex';
      } else {
        AppStore.showToast(`Failed to load calendar: ${err.message}`, 'error');
      }
    }

    try {
      const brand = AppStore.state.currentBrand || {};
      const industry = brand.industry || '';
      const state = brand.city || '';

      const festivalsData = await API.festivals.list(year, month, industry, state);
      const keyDatesData = await API.brandKeyDates.list(brandId, month);
      AppStore.state.specialDays = {
        festivals: festivalsData.festivals || [],
        keyDates: keyDatesData || []
      };
    } catch (err) {
      console.warn('Failed to load special days:', err);
      AppStore.state.specialDays = { festivals: [], keyDates: [] };
    }

    hideLoader();

    // Always render so special days show up
    renderCalendarEvents();
  }

  async function loadActiveCampaigns() {
    try {
      const campaigns = await API.campaigns.listForBrand(brandId);
      allCampaigns = campaigns || [];
      const container = document.getElementById('active-campaigns-container');

      if (!campaigns || campaigns.length === 0) {
        container.innerHTML = '<p style="font-size: 11px; color: var(--text-faint);">No active campaigns.</p>';
        return;
      }

      let html = '';
      campaigns.forEach(c => {
        const color = getCampaignColor(c.id);
        html += `
          <div class="campaign-item" style="padding: 8px; margin-bottom: 8px; background: var(--surface2); border-radius: 6px; cursor: pointer; border-left: 3px solid ${color}; transition: background 0.15s ease;" 
               onclick="openCampaignDrawer('${c.id}')"
               onmouseover="this.style.background='var(--surface3)'" 
               onmouseout="this.style.background='var(--surface2)'">
            <div style="display: flex; justify-content: space-between; align-items: flex-start;">
              <div style="font-size: 13px; font-weight: 600; color: var(--text);">${escapeHtml(c.name)}</div>
              <button onclick="event.stopPropagation(); window.gotoCampaignDate('${c.launch_date}')" style="background:none; border:none; color:var(--text-muted); cursor:pointer; font-size:11px; text-decoration:underline;">Jump to Date</button>
            </div>
            <div style="font-size: 11px; color: var(--text-faint); margin-top: 4px;">Launch: ${c.launch_date} ${c.campaign_type ? '• ' + c.campaign_type : ''}</div>
          </div>
        `;
      });
      container.innerHTML = html;

      // Attach global function so onclick works
      window.gotoCampaignDate = function (dateStr) {
        if (calendarInstance) {
          calendarInstance.gotoDate(dateStr);
          updateActiveMonthScope();
        }
      };

    } catch (err) {
      console.error("Failed to load active campaigns", err);
    }
  }

  // --- STATE LISTENERS (PUB/SUB) ---
  AppStore.subscribe('posts', (posts) => {
    renderCalendarEvents();
    renderPillarsDistribution();
  });

  AppStore.subscribe('filters', (filters) => {
    // Sync filters active styling
    // Platform pills
    platformFilterWrapper.querySelectorAll('.pill').forEach(btn => {
      const plat = btn.getAttribute('data-platform');
      if (plat === (filters.platform || 'all')) {
        btn.classList.add('active');
      } else {
        btn.classList.remove('active');
      }
    });

    // Status list
    statusFilterWrapper.querySelectorAll('.status-filter-btn').forEach(btn => {
      const status = btn.getAttribute('data-status');
      if (status === (filters.status || 'all')) {
        btn.classList.add('active');
      } else {
        btn.classList.remove('active');
      }
    });

    renderCalendarEvents();
  });

  // --- FILTERS & RENDERERS ---
  function renderCalendarEvents() {
    if (!calendarInstance) return;

    calendarInstance.removeAllEvents();

    const posts = AppStore.state.posts || [];
    const filters = AppStore.state.filters;

    // Filter posts
    const filtered = posts.filter(post => {
      const matchPlatform = !filters.platform || filters.platform === 'all' || post.platform.toLowerCase() === filters.platform.toLowerCase();
      const matchStatus = !filters.status || filters.status === 'all' || post.status.toLowerCase() === filters.status.toLowerCase();
      return matchPlatform && matchStatus;
    });

    // Map to FullCalendar events schema
    const fcEvents = filtered.map(post => {
      const hasCaption = !!(post.caption_primary || post.caption_secondary);
      let isHighlightCampaign = false;
      let campaignColor = null;

      if (post.campaign_id) {
        const camp = allCampaigns.find(c => c.id === post.campaign_id);
        if (camp && camp.campaign_type !== 'always_on') {
          isHighlightCampaign = true;
          campaignColor = getCampaignColor(post.campaign_id);
        }
      }

      return {
        id: post.id,
        title: post.content_idea || 'No Title',
        start: post.scheduled_time ? `${post.scheduled_date}T${post.scheduled_time}` : post.scheduled_date,
        allDay: !post.scheduled_time,
        classNames: [
          `platform-${post.platform.toLowerCase()}`,
          `event-${post.status.toLowerCase()}`,
          hasCaption ? 'has-caption' : '',
          isHighlightCampaign ? 'campaign-post' : ''
        ],
        extendedProps: {
          platform: post.platform,
          priority: post.priority,
          status: post.status,
          has_caption: hasCaption,
          campaign_color: campaignColor
        }
      };
    });

    // Append special days
    if (AppStore.state.specialDays) {
      // AppStore.state.specialDays.festivals.forEach(fest => {
      // Festivals have been moved to the side drawer, so they are no longer rendered on the grid directly.
      // });

      AppStore.state.specialDays.keyDates.forEach(kd => {
        const dateStr = `${activeYear}-${String(kd.month).padStart(2, '0')}-${String(kd.day).padStart(2, '0')}`;
        fcEvents.push({
          id: 'kd_' + kd.id,
          title: '📌 ' + kd.title,
          start: dateStr,
          allDay: true,
          classNames: ['holiday-event', 'key-date-event'],
          extendedProps: {
            isHoliday: true,
            description: 'Company Key Date',
            suggestion: kd.content_angle || `Celebrate ${kd.title}`
          }
        });
      });
    }

    const sources = calendarInstance.getEventSources();
    sources.forEach(s => s.remove());
    calendarInstance.addEventSource(fcEvents);
  }

  function renderPillarsDistribution() {
    const brand = AppStore.state.currentBrand;
    const posts = AppStore.state.posts || [];

    if (!brand || !brand.content_pillars || brand.content_pillars.length === 0) {
      pillarsDistributionContainer.innerHTML = '<p style="font-size: 11px; color: var(--text-faint);">No pillars configured.</p>';
      return;
    }

    // Count scheduled posts per pillar
    const counts = {};
    posts.forEach(p => {
      if (p.content_pillar) {
        counts[p.content_pillar] = (counts[p.content_pillar] || 0) + 1;
      }
    });

    pillarsDistributionContainer.innerHTML = brand.content_pillars.map(pillar => {
      const count = counts[pillar.name] || 0;
      const target = pillar.frequency_per_month || 4;
      const percent = Math.min((count / target) * 100, 100);

      return `
        <div class="pillar-stat">
          <div class="pillar-stat-info">
            <span class="pillar-stat-name" title="${escapeHtml(pillar.name)}">${escapeHtml(pillar.name)}</span>
            <span class="pillar-stat-count">${count}/${target}</span>
          </div>
          <div class="pillar-stat-track">
            <div class="pillar-stat-bar" style="width: ${percent}%;"></div>
          </div>
        </div>
      `;
    }).join('');
  }

  // --- ACTIONS NAVIGATION HANDLERS ---
  prevMonthBtn.addEventListener('click', () => {
    if (calendarInstance) {
      calendarInstance.prev();
      updateActiveMonthScope();
    }
  });

  nextMonthBtn.addEventListener('click', () => {
    if (calendarInstance) {
      calendarInstance.next();
      updateActiveMonthScope();
    }
  });

  todayBtn.addEventListener('click', () => {
    if (calendarInstance) {
      calendarInstance.today();
      updateActiveMonthScope();
    }
  });

  async function updateActiveMonthScope() {
    const currentViewDate = calendarInstance.getDate();
    activeMonth = currentViewDate.getMonth() + 1;
    activeYear = currentViewDate.getFullYear();
    await loadMonthlyCalendar(activeYear, activeMonth);
    if (typeof loadContextButton === 'function') {
      await loadContextButton(activeYear, activeMonth);
    }
  }

  // Bind platforms filter pills
  platformFilterWrapper.addEventListener('click', (e) => {
    const btn = e.target.closest('.pill');
    if (btn) {
      const platform = btn.getAttribute('data-platform');
      AppStore.setFilter('platform', platform);
    }
  });

  // Bind status filter options
  statusFilterWrapper.addEventListener('click', (e) => {
    const btn = e.target.closest('.status-filter-btn');
    if (btn) {
      const status = btn.getAttribute('data-status');
      AppStore.setFilter('status', status);
    }
  });

  // --- MODAL GENERATION CALENDAR TRIGGERS ---
  const toggleMultiSelectBtn = document.getElementById('toggle-multi-select-btn');
  if (toggleMultiSelectBtn) {
    toggleMultiSelectBtn.addEventListener('click', () => {
      isSelectionMode = !isSelectionMode;
      if (isSelectionMode) {
        toggleMultiSelectBtn.style.backgroundColor = 'var(--accent)';
        toggleMultiSelectBtn.style.color = 'white';
        toggleMultiSelectBtn.style.borderColor = 'var(--accent)';
        AppStore.showToast('Selection Mode On: Click dates to select them', 'info');
      } else {
        toggleMultiSelectBtn.style.backgroundColor = 'var(--surface)';
        toggleMultiSelectBtn.style.color = 'var(--text-muted)';
        toggleMultiSelectBtn.style.borderColor = 'var(--border)';
        // clear selections
        selectedTargetDates = [];
        document.querySelectorAll('.selected-target-date').forEach(el => el.classList.remove('selected-target-date'));
        document.getElementById('generate-target-dates-btn').style.display = 'none';
      }
    });
  }

  const generateTargetDatesBtn = document.getElementById('generate-target-dates-btn');
  if (generateTargetDatesBtn) {
    generateTargetDatesBtn.addEventListener('click', async () => {
      if (selectedTargetDates.length === 0) return;

      let payload;

      if (isSelectionMode) {
        // Filter empty platforms
        const platformOptions = [];
        if (document.getElementById('gen-plat-ig') && document.getElementById('gen-plat-ig').checked) platformOptions.push('Instagram');
        if (document.getElementById('gen-plat-li') && document.getElementById('gen-plat-li').checked) platformOptions.push('LinkedIn');
        if (document.getElementById('gen-plat-fb') && document.getElementById('gen-plat-fb').checked) platformOptions.push('Facebook');
        if (platformOptions.length === 0) {
          platformOptions.push('Instagram', 'LinkedIn', 'Facebook'); // fallback
        }

        const instructions = window.prompt("Any specific topics or instructions for these posts? (Optional)");
        // If user hits Cancel on prompt, abort generation
        if (instructions === null) {
          return;
        }

        payload = {
          brand_id: brandId,
          month: activeMonth,
          year: activeYear,
          platforms: platformOptions,
          creativity_level: parseInt(document.getElementById('gen-creativity').value, 10),
          duration_days: 30, // Ignored by backend when target_dates is present
          target_dates: selectedTargetDates,
          user_instructions: instructions.trim()
        };
      } else {
        // Fallback for non-multi-select flow
        const platformOptions = ['Instagram', 'LinkedIn', 'Facebook'];
        payload = {
          brand_id: brandId,
          month: activeMonth,
          year: activeYear,
          platforms: platformOptions,
          creativity_level: parseInt(document.getElementById('gen-creativity').value, 10),
          duration_days: 30,
          target_dates: selectedTargetDates
        };
      }

      generateTargetDatesBtn.disabled = true;
      const originalText = generateTargetDatesBtn.innerHTML;
      generateTargetDatesBtn.innerHTML = 'Generating...';

      AppStore.showToast(`Starting generation for ${selectedTargetDates.length} dates... this might take 30-40 seconds.`, 'info');

      try {
        const newCalendar = await API.calendar.generate(payload);
        AppStore.setCurrentCalendar(newCalendar);

        // Reset selection
        isSelectionMode = false;
        toggleMultiSelectBtn.style.backgroundColor = 'var(--surface)';
        toggleMultiSelectBtn.style.color = 'var(--text-muted)';
        toggleMultiSelectBtn.style.borderColor = 'var(--border)';
        selectedTargetDates = [];
        document.querySelectorAll('.selected-target-date').forEach(el => el.classList.remove('selected-target-date'));
        generateTargetDatesBtn.style.display = 'none';

        // Render
        if (calendarInstance) calendarInstance.refetchEvents();
        AppStore.showToast('Posts generated for target dates successfully!', 'success');
      } catch (err) {
        AppStore.showToast(`Generation failed: ${err.message}`, 'error');
      } finally {
        generateTargetDatesBtn.innerHTML = originalText;
        generateTargetDatesBtn.disabled = false;
      }
    });
  }

  openGenerateModalBtn.addEventListener('click', () => {
    // Seed modal month/year based on current active view
    document.getElementById('gen-month').value = activeMonth.toString();
    document.getElementById('gen-year').value = activeYear.toString();
    generateModal.style.display = 'flex';
  });

  emptyStateGenerateBtn.addEventListener('click', () => {
    document.getElementById('gen-month').value = activeMonth.toString();
    document.getElementById('gen-year').value = activeYear.toString();
    generateModal.style.display = 'flex';
  });

  closeGenerateModal.addEventListener('click', () => {
    generateModal.style.display = 'none';
  });

  // --- SETTINGS MODAL LOGIC ---
  const sidebarEditProfileBtn = document.getElementById('sidebar-edit-profile-btn');
  if (sidebarEditProfileBtn) {
    sidebarEditProfileBtn.addEventListener('click', () => {
      openSettingsBtn.click();
    });
  }

  function updateSidebarProfile(brand) {
    const summaryEl = document.getElementById('sidebar-brand-summary');
    if (summaryEl) {
      let sum = brand.brand_summary;
      if (typeof sum === 'string' && sum.trim().startsWith('{')) {
        try { sum = JSON.parse(sum).response || sum; } catch (e) { }
      }
      summaryEl.textContent = sum || 'No summary generated yet.';
    }
  }

  openSettingsBtn.addEventListener('click', () => {
    settingsModal.style.display = 'flex';

    // Populate form with current brand state
    const brand = AppStore.state.currentBrand;
    if (brand) {
      document.getElementById('settings-tagline').value = brand.tagline || '';
      document.getElementById('settings-description').value = brand.description || '';
      let sum = brand.brand_summary || '';
      if (typeof sum === 'string' && sum.trim().startsWith('{')) {
        try { sum = JSON.parse(sum).response || sum; } catch (e) { }
      }
      document.getElementById('settings-summary').value = sum;
      document.getElementById('settings-formality').value = brand.voice_formality || 5;
      document.getElementById('settings-humor').value = brand.voice_humor || 5;
      
      const statusDiv = document.getElementById('analyze-ig-status');
      if (brand.instagram_insights) {
        statusDiv.style.display = 'block';
        statusDiv.style.color = "green";
        statusDiv.innerHTML = `✅ Analysis Data Loaded.<br><br>
        <b>Posts Analyzed:</b> ${brand.instagram_insights.posts_scraped_count || 'N/A'}<br>
        <b>Visual Style:</b> ${brand.instagram_insights.visual_style}<br>
        <b>Found Tone:</b> ${brand.instagram_insights.text_tone}<br>
        <b>Top Hashtags:</b> ${brand.instagram_insights.top_hashtags}`;
      } else {
        statusDiv.style.display = 'none';
        statusDiv.innerHTML = '';
      }
    }

    loadKeyDates();
  });

  closeSettingsModal.addEventListener('click', async () => {
    settingsModal.style.display = 'none';
    // Refresh the calendar so any newly added/deleted custom dates show up immediately
    await loadMonthlyCalendar(activeYear, activeMonth);
  });

  settingsTabs.forEach(tab => {
    tab.addEventListener('click', (e) => {
      // Update tab active state
      settingsTabs.forEach(t => {
        t.classList.remove('active');
        t.style.color = 'var(--text-muted)';
        t.style.fontWeight = 'normal';
      });
      e.target.classList.add('active');
      e.target.style.color = 'var(--text)';
      e.target.style.fontWeight = '600';

      // Switch panels
      document.querySelectorAll('.settings-content .tab-pane').forEach(pane => {
        pane.style.display = 'none';
      });
      document.getElementById(e.target.getAttribute('data-tab')).style.display = 'block';
    });
  });

  // Handle single AI Generation for Holiday/Manual modal
  const generateHolidayBtn = document.getElementById('generate-holiday-post-btn');
  if (generateHolidayBtn) {
    generateHolidayBtn.addEventListener('click', async () => {
      const date = document.getElementById('manual-date').value;
      const platform = document.getElementById('manual-platform').value;
      const idea = document.getElementById('manual-idea').value;

      document.getElementById('manual-post-modal').style.display = 'none';
      showLoader(`Generating AI post for ${date}...`);

      try {
        const payload = {
          brand_id: brandId,
          month: activeMonth,
          year: activeYear,
          platforms: [platform],
          target_dates: [date],
          user_instructions: idea ? `Focus entirely on this topic: ${idea}` : ''
        };

        await API.calendar.generate(payload);
        await loadMonthlyCalendar(activeYear, activeMonth);
        AppStore.showToast(`Successfully generated AI post for ${date}!`, 'success');
      } catch (err) {
        AppStore.showToast(`Failed to generate post: ${err.message}`, 'error');
      } finally {
        hideLoader();
      }
    });
  }

  saveProfileBtn.addEventListener('click', async () => {
    const payload = {
      tagline: document.getElementById('settings-tagline').value,
      description: document.getElementById('settings-description').value,
      brand_summary: document.getElementById('settings-summary').value,
      voice_formality: parseInt(document.getElementById('settings-formality').value, 10),
      voice_humor: parseInt(document.getElementById('settings-humor').value, 10)
    };

    saveProfileBtn.textContent = 'Saving...';
    try {
      await API.brands.update(brandId, payload);
      AppStore.showToast('Profile updated successfully!', 'success');
      // Update local UI state
      const updatedBrand = { ...AppStore.state.currentBrand, ...payload };
      AppStore.setCurrentBrand(updatedBrand);
      updateSidebarProfile(updatedBrand);
    } catch (err) {
      console.error(err);
      AppStore.showToast('Failed to update profile', 'error');
    }
    saveProfileBtn.textContent = 'Save Profile';
  });

  async function loadKeyDates() {
    keyDatesList.innerHTML = '<p style="font-size: 12px; color: var(--text-faint);">Loading...</p>';
    try {
      const dates = await API.brandKeyDates.get(brandId);
      if (dates.length === 0) {
        keyDatesList.innerHTML = '<p style="font-size: 12px; color: var(--text-faint);">No key dates added yet.</p>';
        return;
      }

      keyDatesList.innerHTML = dates.map(d => `
        <div style="display: flex; justify-content: space-between; align-items: center; padding: 8px 12px; border: 1px solid var(--border); border-radius: var(--radius); background: var(--bg-alt);">
          <div>
            <strong>${d.title}</strong>
            <div style="font-size: 11px; color: var(--text-muted);">${d.month}/${d.day} (${d.date_type})</div>
          </div>
          <button class="btn btn-ghost btn-sm btn-delete-kd" data-id="${d.id}" style="color: var(--red);">Delete</button>
        </div>
      `).join('');

      // Bind delete buttons
      document.querySelectorAll('.btn-delete-kd').forEach(btn => {
        btn.addEventListener('click', async (e) => {
          const id = e.target.getAttribute('data-id');
          if (confirm('Delete this key date?')) {
            e.target.textContent = '...';
            await API.brandKeyDates.delete(brandId, id);
            loadKeyDates();
          }
        });
      });
    } catch (err) {
      keyDatesList.innerHTML = '<p style="color: var(--red);">Error loading dates.</p>';
    }
  }

  saveKeyDateBtn.addEventListener('click', async () => {
    const title = document.getElementById('kd-name').value;
    const month = parseInt(document.getElementById('kd-month').value, 10);
    const day = parseInt(document.getElementById('kd-day').value, 10);
    const type = document.getElementById('kd-type').value;

    if (!title || !month || !day) {
      AppStore.showToast('Please fill all fields', 'warning');
      return;
    }

    saveKeyDateBtn.textContent = 'Adding...';
    try {
      await API.brandKeyDates.create(brandId, {
        title, month, day, date_type: type
      });
      AppStore.showToast('Key date added!', 'success');
      document.getElementById('kd-name').value = '';
      document.getElementById('kd-month').value = '';
      document.getElementById('kd-day').value = '';
      loadKeyDates();
    } catch (err) {
      AppStore.showToast('Failed to add date', 'error');
    }
    saveKeyDateBtn.textContent = 'Add Key Date';
  });

  // Start calendar generation via AI
  startGenerationBtn.addEventListener('click', async () => {
    const year = parseInt(document.getElementById('gen-year').value, 10);
    const month = parseInt(document.getElementById('gen-month').value, 10);

    const today = new Date();
    if (year < today.getFullYear() || (year === today.getFullYear() && month < today.getMonth() + 1)) {
      AppStore.showToast('Cannot generate posts for past months.', 'warning');
      return;
    }

    // Build platforms list
    const platforms = [];
    if (document.getElementById('gen-plat-ig').checked) platforms.push('Instagram');
    if (document.getElementById('gen-plat-li').checked) platforms.push('LinkedIn');
    if (document.getElementById('gen-plat-fb').checked) platforms.push('Facebook');

    if (platforms.length === 0) {
      AppStore.showToast('Please select at least one social media platform.', 'warning');
      return;
    }

    generateModal.style.display = 'none';
    showLoader('Calling Gemini to draft monthly schedules...');

    const creativityLevel = parseInt(document.getElementById('gen-creativity').value, 10) || 0;
    const durationDays = parseInt(document.getElementById('gen-duration').value, 10) || 30;
    const userInstructions = document.getElementById('gen-instructions') ? document.getElementById('gen-instructions').value.trim() : "";

    try {
      const payload = { brand_id: brandId, year, month, platforms, creativity_level: creativityLevel, duration_days: durationDays, user_instructions: userInstructions };
      const response = await API.calendar.generate(payload);

      AppStore.showToast(`Successfully generated ${response.total_posts} posts!`, 'success');

      // Update active month values and reload
      activeMonth = month;
      activeYear = year;

      // Update calendar internal pointer if it exists
      if (calendarInstance) {
        calendarInstance.gotoDate(`${year}-${String(month).padStart(2, '0')}-01`);
      }

      await loadMonthlyCalendar(year, month);
      await loadApprovalQueueBadge();
    } catch (err) {
      hideLoader();
      if (err.status === 409 && err.detail && err.detail.calendar_id) {
        openRegenerateWizard(err.detail.calendar_id, platforms, creativityLevel);
      } else {
        AppStore.showToast(`Generation failed: ${err.message}`, 'error');
      }
    }
  });

  // --- REGENERATE CALENDAR WIZARD ---
  const regenerateModal = document.getElementById('regenerate-calendar-modal');
  const closeRegenerateModal = document.getElementById('close-regenerate-modal');
  const startRegenerationBtn = document.getElementById('start-regeneration-btn');
  const regenerateDraftsList = document.getElementById('regenerate-drafts-list');

  let currentRegenerateContext = null;

  async function openRegenerateWizard(calendarId, platforms, creativityLevel) {
    currentRegenerateContext = { calendarId, platforms, creativityLevel };
    regenerateModal.style.display = 'flex';
    regenerateDraftsList.innerHTML = '<div style="font-size:12px; color:var(--text-faint); text-align:center; padding: 20px 0;">Loading posts...</div>';

    try {
      const posts = await API.calendar.listPosts(calendarId, { limit: 100 });
      if (!posts || posts.length === 0) {
        regenerateDraftsList.innerHTML = '<div style="font-size:12px; color:var(--text-faint); text-align:center;">No existing posts found.</div>';
        return;
      }

      let html = '';
      posts.forEach(p => {
        const isLocked = p.status === 'approved' || p.is_manual;
        const dt = new Date(p.scheduled_date).toLocaleDateString('en-US', { month: 'short', day: 'numeric' });

        if (isLocked) {
          html += `
            <div style="display:flex; align-items:flex-start; gap:8px; padding:6px; opacity:0.6; background:var(--bg); border-radius:4px;">
              <input type="checkbox" disabled checked>
              <div style="flex:1;">
                <div style="font-size:11px; font-weight:600;">🔒 [Locked] ${dt} - ${p.platform}</div>
                <div style="font-size:11px; color:var(--text-muted); margin-top:2px;">${escapeHtml(p.content_idea || '')}</div>
              </div>
            </div>
          `;
        } else {
          html += `
            <label style="display:flex; align-items:flex-start; gap:8px; padding:6px; background:var(--bg); border-radius:4px; cursor:pointer; transition: background 0.2s;">
              <input type="checkbox" class="regenerate-keep-cb" value="${p.id}">
              <div style="flex:1;">
                <div style="font-size:11px; font-weight:600;">${dt} - ${p.platform}</div>
                <div style="font-size:11px; color:var(--text-muted); margin-top:2px;">${escapeHtml(p.content_idea || '')}</div>
              </div>
            </label>
          `;
        }
      });

      regenerateDraftsList.innerHTML = html;
    } catch (err) {
      regenerateDraftsList.innerHTML = '<div style="font-size:12px; color:var(--red); text-align:center;">Failed to load existing posts.</div>';
    }
  }

  if (closeRegenerateModal) {
    closeRegenerateModal.addEventListener('click', () => {
      regenerateModal.style.display = 'none';
      currentRegenerateContext = null;
    });
  }

  if (startRegenerationBtn) {
    startRegenerationBtn.addEventListener('click', async () => {
      if (!currentRegenerateContext) return;

      // Gather checked draft IDs
      const keepPostIds = [];
      document.querySelectorAll('.regenerate-keep-cb:checked').forEach(cb => {
        keepPostIds.push(cb.value);
      });

      regenerateModal.style.display = 'none';
      showLoader('Regenerating calendar and keeping selected drafts...');

      try {
        const payload = {
          keep_post_ids: keepPostIds,
          platforms: currentRegenerateContext.platforms,
          creativity_level: currentRegenerateContext.creativityLevel
        };
        const response = await API.calendar.regenerate(currentRegenerateContext.calendarId, payload);

        AppStore.showToast(`Successfully regenerated calendar!`, 'success');

        // Update calendar view
        if (calendarInstance) {
          calendarInstance.refetchEvents();
        }
        await loadMonthlyCalendar(activeYear, activeMonth);
        await loadApprovalQueueBadge();
      } catch (err) {
        hideLoader();
        AppStore.showToast(`Regeneration failed: ${err.message}`, 'error');
      }

      currentRegenerateContext = null;
    });
  }

  // --- BATCH GENERATE CAPTIONS ---
  batchCaptionsBtn.addEventListener('click', async () => {
    const calendar = AppStore.state.currentCalendar;
    if (!calendar) {
      AppStore.showToast('No calendar schedule loaded for this month.', 'warning');
      return;
    }

    showLoader('Generating captions for all scheduled drafts...');
    try {
      const response = await API.captions.batchGenerate(calendar.id, null, false);
      AppStore.showToast(`Success! Generated captions for ${response.captions_generated} posts.`, 'success');

      // Reload calendar list
      await loadMonthlyCalendar(activeYear, activeMonth);
      await loadApprovalQueueBadge();
    } catch (err) {
      hideLoader();
      AppStore.showToast(`Batch generation failed: ${err.message}`, 'error');
    }
  });

  // --- ANALYZE HUMAN EDIT HISTORY PATTERNS ---
  analyzePatternsBtn.addEventListener('click', async () => {
    showLoader('Analyzing history edits & building voice recommendations...');
    try {
      const response = await API.captions.analysePatterns(brandId);
      hideLoader();

      // Show detail modal overlay with summary findings
      let modalOverlay = document.createElement('div');
      modalOverlay.className = 'modal-overlay';
      modalOverlay.id = 'patterns-result-modal';
      modalOverlay.innerHTML = `
        <div class="modal" style="max-width: 540px;">
          <div class="modal-header">
            <h3>Voice Pattern Analysis</h3>
            <button class="btn btn-ghost btn-icon" onclick="document.getElementById('patterns-result-modal').remove()" style="border-radius: 50%; width: 28px; height: 28px;">&times;</button>
          </div>
          <p><strong>Edits Analyzed:</strong> ${response.edits_analysed}</p>
          <div class="amber-box" style="margin-bottom: var(--space-md);">
            ${escapeHtml(response.pattern_summary)}
          </div>
          <button class="btn btn-primary" style="width: 100%;" onclick="document.getElementById('patterns-result-modal').remove()">Acknowledge Preferences</button>
        </div>
      `;
      document.body.appendChild(modalOverlay);

    } catch (err) {
      hideLoader();
      AppStore.showToast(`Analysis failed: ${err.message}`, 'error');
    }
  });

  // --- UTILITIES SKELETON HELPERS ---
  function showLoader(text) {
    loadingStatusText.textContent = text;
    loadingOverlay.style.display = 'flex';
  }

  function hideLoader() {
    loadingOverlay.style.display = 'none';
  }

  function formatDate(dateObj) {
    const y = dateObj.getFullYear();
    const m = String(dateObj.getMonth() + 1).padStart(2, '0');
    const d = String(dateObj.getDate()).padStart(2, '0');
    return `${y}-${m}-${d}`;
  }

  function formatTime(dateObj) {
    const h = String(dateObj.getHours()).padStart(2, '0');
    const m = String(dateObj.getMinutes()).padStart(2, '0');
    const s = String(dateObj.getSeconds()).padStart(2, '0');
    return `${h}:${m}:${s}`;
  }

  function escapeHtml(str) {
    if (!str) return '';
    return str
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#039;");
  }

  // Bind empty state generate trigger
  const emptyStateGenBtn = document.getElementById('empty-state-generate-btn');
  if (emptyStateGenBtn) {
    emptyStateGenBtn.addEventListener('click', () => {
      document.getElementById('gen-month').value = activeMonth.toString();
      document.getElementById('gen-year').value = activeYear.toString();
      generateModal.style.display = 'flex';
    });
  }

  async function loadApprovalQueueBadge() {
    try {
      const queue = await API.posts.getApprovalQueue(brandId);
      const badgeBtn = document.getElementById('approval-queue-badge-btn');
      const badgeCount = document.getElementById('pending-approval-count');
      if (badgeBtn && badgeCount) {
        if (queue.total_pending > 0) {
          badgeCount.textContent = queue.total_pending;
          badgeBtn.href = `approval.html?brand=${brandId}`;
          badgeBtn.style.display = 'inline-flex';
        } else {
          badgeBtn.style.display = 'none';
        }
      }
    } catch (err) {
      console.warn('Failed to load approval queue badge:', err);
    }
  }

  // --- MANUAL POST LOGIC ---
  const openManualBtn = document.getElementById('open-manual-post-btn');
  const closeManualBtn = document.getElementById('close-manual-post-modal');
  const manualModal = document.getElementById('manual-post-modal');
  const saveManualBtn = document.getElementById('save-manual-post-btn');
  const suggestCreativeBtn = document.getElementById('suggest-creative-btn');

  if (openManualBtn) {
    openManualBtn.addEventListener('click', () => {
      // Set default date to today or active month
      const today = new Date();
      let defaultDateStr;
      if (activeMonth === today.getMonth() + 1 && activeYear === today.getFullYear()) {
        defaultDateStr = today.toISOString().split('T')[0];
      } else {
        defaultDateStr = `${activeYear}-${activeMonth.toString().padStart(2, '0')}-01`;
      }
      document.getElementById('manual-date').value = defaultDateStr;
      document.getElementById('manual-idea').value = '';

      manualModal.style.display = 'flex';
    });
  }

  if (closeManualBtn) {
    closeManualBtn.addEventListener('click', () => {
      manualModal.style.display = 'none';
    });
  }

  // Save manual post as draft
  let tempManualPostId = null; // Track if we are editing an un-briefed post

  if (saveManualBtn) {
    saveManualBtn.addEventListener('click', async () => {
      const date = document.getElementById('manual-date').value;
      const platform = document.getElementById('manual-platform').value;
      const type = document.getElementById('manual-post-type').value;
      const idea = document.getElementById('manual-idea').value.trim();

      if (!date || !idea) {
        AppStore.showToast('Please provide a date and an idea.', 'warning');
        return;
      }

      const parts = date.split('-');
      const inputDate = new Date(parts[0], parts[1] - 1, parts[2]);
      const today = new Date();
      today.setHours(0, 0, 0, 0);
      if (inputDate < today) {
        AppStore.showToast('Cannot create manual posts for past dates.', 'warning');
        return;
      }

      saveManualBtn.disabled = true;
      saveManualBtn.textContent = 'Saving...';

      try {
        const payload = {
          scheduled_date: date,
          platform: platform,
          post_type: type,
          content_idea: idea,
          priority: 'medium'
        };

        const newPost = await API.posts.createManual(brandId, payload);
        AppStore.showToast('Manual post added to calendar!', 'success');
        tempManualPostId = newPost.id;

        // Reload active month so calendar shows new event
        const d = new Date(date);
        if (d.getMonth() + 1 === activeMonth && d.getFullYear() === activeYear) {
          await loadMonthlyCalendar(activeYear, activeMonth);
        }

        // Don't close modal if they want to hit suggest creative next!
        saveManualBtn.textContent = 'Saved!';
        setTimeout(() => { saveManualBtn.textContent = 'Save to Calendar'; saveManualBtn.disabled = false; }, 2000);

      } catch (err) {
        AppStore.showToast('Error saving post: ' + err.message, 'error');
        saveManualBtn.textContent = 'Save to Calendar';
        saveManualBtn.disabled = false;
      }
    });
  }

  // Request AI Creative Brief
  if (suggestCreativeBtn) {
    suggestCreativeBtn.addEventListener('click', async () => {
      const idea = document.getElementById('manual-idea').value.trim();

      if (!idea) {
        AppStore.showToast('Please write an idea first.', 'warning');
        return;
      }

      if (!tempManualPostId) {
        AppStore.showToast('Please save the post first before getting creative suggestions.', 'info');
        return;
      }

      suggestCreativeBtn.disabled = true;
      const originalText = suggestCreativeBtn.innerHTML;
      suggestCreativeBtn.innerHTML = '✨ Generating Brief...';

      try {
        const brief = await API.posts.suggestCreativeBrief(tempManualPostId, { user_idea: idea });
        AppStore.showToast('AI Creative Brief generated!', 'success');

        // Replace input with the brief logic for user to see
        document.getElementById('manual-idea').value =
          "HOOK:\n" + brief.hook_suggestion +
          "\n\nVISUAL:\n" + brief.visual_direction +
          "\n\nANGLE:\n" + brief.copywriting_angle;

        // Reload calendar
        await loadMonthlyCalendar(activeYear, activeMonth);

      } catch (err) {
        AppStore.showToast('Failed to generate brief: ' + err.message, 'error');
      } finally {
        suggestCreativeBtn.innerHTML = originalText;
        suggestCreativeBtn.disabled = false;
      }
    });
  }

  // --- FESTIVAL POST MODAL LOGIC ---

  /**
   * Opens the festival-specific post creation modal.
   * Populates the title, date, suggested angle, and clears the optional context field.
   * @param {Object} fcEvent - FullCalendar event object for the clicked festival
   */
  function openFestivalModal(fcEvent) {
    const festivalName = fcEvent.extendedProps.festivalName || fcEvent.title.replace(/^[🎉📅📌]\s*/u, '');
    const suggestion = fcEvent.extendedProps.suggestion || '';
    const dateStr = fcEvent.startStr.split('T')[0];
    const isLunar = fcEvent.extendedProps.isLunar;

    // Populate modal fields
    document.getElementById('festival-modal-title').textContent = `🎉 Create post for ${festivalName}`;
    document.getElementById('festival-modal-meta').textContent =
      isLunar
        ? `📅 Lunar festival — please select the exact date for this year below.`
        : `📅 Date: ${dateStr}`;

    const dateGroup = document.getElementById('festival-date-group');
    const exactDateInput = document.getElementById('festival-exact-date');
    if (isLunar) {
      dateGroup.style.display = 'block';
      exactDateInput.value = dateStr;
    } else {
      dateGroup.style.display = 'none';
      exactDateInput.value = '';
    }

    const angleBox = document.getElementById('festival-angle-box');
    angleBox.textContent = suggestion
      ? `💡 AI suggested angle: ${suggestion}`
      : `Create a post celebrating ${festivalName}`;

    // Store date on the button for the generate handler
    const generateBtn = document.getElementById('festival-generate-btn');
    generateBtn.dataset.date = dateStr;
    generateBtn.dataset.festivalName = festivalName;
    generateBtn.dataset.angle = suggestion;

    // Clear optional context field
    document.getElementById('festival-extra-context').value = '';

    document.getElementById('festival-post-modal').style.display = 'flex';
  }

  // Close festival modal
  const closeFestivalModalBtn = document.getElementById('close-festival-post-modal');
  if (closeFestivalModalBtn) {
    closeFestivalModalBtn.addEventListener('click', () => {
      document.getElementById('festival-post-modal').style.display = 'none';
    });
  }

  // Close on overlay click
  document.getElementById('festival-post-modal')?.addEventListener('click', function (e) {
    if (e.target === this) this.style.display = 'none';
  });

  // Generate festival post button
  const festivalGenerateBtn = document.getElementById('festival-generate-btn');
  if (festivalGenerateBtn) {
    festivalGenerateBtn.addEventListener('click', async () => {
      let date = festivalGenerateBtn.dataset.date;
      
      // Override date if the exact date picker is visible
      const dateGroup = document.getElementById('festival-date-group');
      const exactDateInput = document.getElementById('festival-exact-date');
      if (dateGroup.style.display === 'block' && exactDateInput.value) {
        date = exactDateInput.value;
      }
      
      const festivalName = festivalGenerateBtn.dataset.festivalName;
      const angle = festivalGenerateBtn.dataset.angle;
      const extraContext = document.getElementById('festival-extra-context').value.trim();
      const platform = document.getElementById('festival-platform').value;

      if (!date || !festivalName) {
        AppStore.showToast('Festival data missing. Please reopen the festival.', 'warning');
        return;
      }

      // Build the idea: festival angle is the foundation, user's context is appended
      let ideaForAI = `Create a post for ${festivalName}.`;
      if (angle && !angle.startsWith('📅')) {
        ideaForAI += ` Angle: ${angle}`;
      }
      if (extraContext) {
        ideaForAI += ` Additional context from team: ${extraContext}`;
      }

      // Disable button and show loading state
      festivalGenerateBtn.disabled = true;
      festivalGenerateBtn.textContent = '⏳ Generating...';

      try {
        // Step 1: Create a manual post draft with the festival idea
        const payload = {
          scheduled_date: date,
          platform: platform,
          post_type: 'static',
          content_idea: ideaForAI,
          occasion_tie_in: festivalName,
          priority: 'high'
        };

        const newPost = await API.posts.createManual(brandId, payload);
        
        // Step 1.5: Call AI to suggest creative brief (hook, visual, angle)
        festivalGenerateBtn.textContent = '⏳ Writing creative brief...';
        await API.posts.suggestCreativeBrief(newPost.id, { user_idea: ideaForAI });
        
        AppStore.showToast(`📝 Festival post draft saved for ${festivalName}!`, 'success');

        // Step 2: Reload calendar so the new draft appears
        const d = new Date(date);
        if (d.getMonth() + 1 === activeMonth && d.getFullYear() === activeYear) {
          await loadMonthlyCalendar(activeYear, activeMonth);
        }

        // Close festival modal
        document.getElementById('festival-post-modal').style.display = 'none';

        // Step 3: Open the post panel for the new draft so user can generate caption straight away
        if (window.PostPanel && newPost?.id) {
          setTimeout(() => window.PostPanel.open(newPost.id), 300);
        }

      } catch (err) {
        AppStore.showToast('Error creating festival post: ' + err.message, 'error');
      } finally {
        festivalGenerateBtn.disabled = false;
        festivalGenerateBtn.textContent = '🎉 Generate Festival Post';
      }
    });
  }

  // --- CAMPAIGN MODAL LOGIC ---
  const campaignModal = document.getElementById('campaign-launch-modal');

  const openCampaignModalBtn = document.getElementById('open-campaign-modal-btn');
  const closeCampaignModal = document.getElementById('close-campaign-modal');
  const cancelCampaignBtn = document.getElementById('cancel-campaign-btn');
  const generateCampaignBtn = document.getElementById('generate-campaign-btn');

  if (openCampaignModalBtn) {
    openCampaignModalBtn.addEventListener('click', () => {
      campaignModal.style.display = 'flex';
      // Default to 14 days from today for launch
      const d = new Date();
      d.setDate(d.getDate() + 14);
      document.getElementById('campaign-launch-date').value = d.toISOString().split('T')[0];
    });
  }

  if (closeCampaignModal) {
    closeCampaignModal.addEventListener('click', () => { campaignModal.style.display = 'none'; });
  }
  if (cancelCampaignBtn) {
    cancelCampaignBtn.addEventListener('click', () => { campaignModal.style.display = 'none'; });
  }

  if (generateCampaignBtn) {
    generateCampaignBtn.addEventListener('click', async () => {
      const name = document.getElementById('campaign-name').value.trim();
      const launchDate = document.getElementById('campaign-launch-date').value;
      const duration = parseInt(document.getElementById('campaign-duration').value, 10);
      const objective = document.getElementById('campaign-objective').value.trim();

      const platforms = Array.from(document.querySelectorAll('input[name="campaign-platform"]:checked')).map(cb => cb.value);

      if (!name || !launchDate || !objective) {
        AppStore.showToast("Please fill out all fields", "error");
        return;
      }
      if (platforms.length === 0) {
        AppStore.showToast("Please select at least one platform", "error");
        return;
      }
      if (duration < 7 || duration > 14) {
        AppStore.showToast("Duration must be between 7 and 14 days", "error");
        return;
      }

      const originalText = generateCampaignBtn.innerHTML;
      generateCampaignBtn.innerHTML = '<span class="spinner" style="width:14px;height:14px;border-width:2px;"></span> Crafting Story Arc...';
      generateCampaignBtn.disabled = true;

      try {
        await API.campaigns.generate({
          brand_id: brandId,
          name: name,
          launch_date: launchDate,
          duration_days: duration,
          objective_description: objective,
          platforms: platforms,
          creativity_level: parseInt(document.getElementById('campaign-creativity').value, 10) || 0,
          voice_formality: parseInt(document.getElementById('campaign-formality').value, 10) || 5,
          voice_humor: parseInt(document.getElementById('campaign-humor').value, 10) || 5,
          voice_boldness: parseInt(document.getElementById('campaign-boldness').value, 10) || 5
        });

        AppStore.showToast("Campaign Arc Generated Successfully!", "success");
        campaignModal.style.display = 'none';

        // Refresh calendar view
        await loadMonthlyCalendar(activeYear, activeMonth);

      } catch (err) {
        AppStore.showToast("Generation failed: " + err.message, "error");
      } finally {
        generateCampaignBtn.innerHTML = originalText;
        generateCampaignBtn.disabled = false;
      }
    });
  }

  // --- FESTIVALS DRAWER LOGIC ---
  const openFestivalsDrawerBtn = document.getElementById('open-festivals-drawer-btn');
  const closeFestivalsDrawerBtn = document.getElementById('close-festivals-drawer-btn');
  const festivalsDrawerOverlay = document.getElementById('festivals-drawer-overlay');
  const festivalsDrawer = document.getElementById('festivals-drawer');
  const festivalsDrawerList = document.getElementById('festivals-drawer-list');
  const bulkAddFestivalsBtn = document.getElementById('bulk-add-festivals-btn');

  function openFestivalsDrawer() {
    renderFestivalsDrawer();
    festivalsDrawerOverlay.style.display = 'block';
    // Small delay to allow display block to apply before animating right
    setTimeout(() => {
      festivalsDrawer.style.right = '0';
    }, 10);
  }

  function closeFestivalsDrawer() {
    festivalsDrawer.style.right = '-500px';
    setTimeout(() => {
      festivalsDrawerOverlay.style.display = 'none';
    }, 280);
  }

  if (openFestivalsDrawerBtn) openFestivalsDrawerBtn.addEventListener('click', openFestivalsDrawer);
  if (closeFestivalsDrawerBtn) closeFestivalsDrawerBtn.addEventListener('click', closeFestivalsDrawer);
  if (festivalsDrawerOverlay) festivalsDrawerOverlay.addEventListener('click', closeFestivalsDrawer);

  function renderFestivalsDrawer() {
    const festivals = AppStore.state.specialDays?.festivals || [];
    
    if (festivals.length === 0) {
      festivalsDrawerList.innerHTML = `<div style="text-align:center; padding: 40px 0; color: var(--text-faint); font-size: 13px;">No relevant festivals found for this month.</div>`;
      bulkAddFestivalsBtn.style.display = 'none';
      return;
    }

    bulkAddFestivalsBtn.style.display = 'block';
    
    festivalsDrawerList.innerHTML = festivals.map(fest => {
      const isLunar = !fest.fixed_day && !!fest.fixed_month;
      const dateDisplay = isLunar 
        ? `<span style="color:var(--yellow); font-weight:600;">📅 Date Varies</span> <span style="font-size:10px;">(Check Regional Calendar)</span>` 
        : `🗓 ${activeYear}-${String(fest.fixed_month).padStart(2, '0')}-${String(fest.fixed_day).padStart(2, '0')}`;
      
      const anglePreview = fest.recommended_angle || `Create a post celebrating ${fest.name}`;
      
      return `
        <div style="background:var(--surface2); border:1px solid var(--border); border-radius:8px; padding:12px; display:flex; flex-direction:column; gap:8px;">
          <div style="display:flex; justify-content:space-between; align-items:flex-start;">
            <div>
              <h4 style="margin:0; font-size:14px; font-weight:600; color:var(--text);">${isLunar ? '📅' : '🎉'} ${escapeHtml(fest.name)}</h4>
              <div style="font-size:11px; color:var(--text-muted); margin-top:2px;">${dateDisplay}</div>
            </div>
            <button class="btn btn-sm btn-ghost add-single-festival-btn" data-id="${fest.id}" data-name="${escapeHtml(fest.name)}" data-lunar="${isLunar}" data-month="${fest.fixed_month}" data-day="${fest.fixed_day}" style="color:var(--accent); border:1px solid var(--accent); padding:4px 8px;">Add</button>
          </div>
          <div style="font-size:11px; color:var(--text-faint); background:var(--bg); padding:6px; border-radius:4px;">
            ${escapeHtml(anglePreview)}
          </div>
        </div>
      `;
    }).join('');

    // Attach click listeners to "Add" buttons
    document.querySelectorAll('.add-single-festival-btn').forEach(btn => {
      btn.addEventListener('click', (e) => {
        const t = e.target;
        const fest = festivals.find(f => f.id == t.getAttribute('data-id'));
        if (fest) {
          // Open the manual generation modal to let the user add the festival immediately
          const mockFcEvent = {
            title: (t.getAttribute('data-lunar') === 'true' ? '📅 ' : '🎉 ') + fest.name,
            extendedProps: {
              festivalId: fest.id,
              festivalName: fest.name,
              isLunar: t.getAttribute('data-lunar') === 'true',
              suggestion: fest.recommended_angle || `Create a post celebrating ${fest.name}`
            }
          };
          openFestivalModal(mockFcEvent);
        }
      });
    });
  }

  // Handle Bulk Addition of Festivals
  if (bulkAddFestivalsBtn) {
    bulkAddFestivalsBtn.addEventListener('click', async () => {
      const festivals = AppStore.state.specialDays?.festivals || [];
      if (festivals.length === 0) return;

      const btnOriginalText = bulkAddFestivalsBtn.innerHTML;
      bulkAddFestivalsBtn.innerHTML = 'Adding...';
      bulkAddFestivalsBtn.disabled = true;

      try {
        let addedCount = 0;
        const currentPosts = [...AppStore.state.posts];
        
        for (const fest of festivals) {
          const isLunar = !fest.fixed_day && !!fest.fixed_month;
          
          // For bulk add, default lunar festivals to the 1st of the month, the user can move them
          const renderDay = isLunar ? 1 : fest.fixed_day;
          const dateStr = `${activeYear}-${String(fest.fixed_month).padStart(2, '0')}-${String(renderDay).padStart(2, '0')}`;
          
          // Create a placeholder block
          const placeholderPayload = {
            brand_id: brandId,
            content_idea: `🎉 Celebrate ${fest.name}`,
            platform: 'Instagram', // Default to IG for placeholder
            status: 'draft',
            priority: 'medium',
            scheduled_date: dateStr,
            scheduled_time: '10:00:00'
          };
          
          // Use the general post create endpoint to drop a placeholder
          const newPost = await API.posts.create(placeholderPayload);
          currentPosts.push(newPost);
          addedCount++;
        }
        
        AppStore.setPosts(currentPosts);
        AppStore.showToast(`Successfully added ${addedCount} festival placeholder(s) to calendar!`, 'success');
        closeFestivalsDrawer();
      } catch (err) {
        AppStore.showToast(`Failed to bulk add festivals: ${err.message}`, 'error');
      } finally {
        bulkAddFestivalsBtn.innerHTML = btnOriginalText;
        bulkAddFestivalsBtn.disabled = false;
      }
    });
  }

});

async function analyzeInstagram() {
  const params = new URLSearchParams(window.location.search);
  const currentBrandId = params.get('brand');
  
  if (!currentBrandId) {
    alert("Please select a brand first.");
    return;
  }
  const username = document.getElementById('analyze-ig-username').value.trim();
  if (!username) {
    alert("Please enter an Instagram username.");
    return;
  }
  
  let scrapeDays = null;
  let oldestPostDate = null;
  const mode = document.querySelector('input[name="ig-scrape-mode"]:checked').value;
  if (mode === 'days') {
    scrapeDays = parseInt(document.getElementById('analyze-ig-days').value, 10);
    if (!scrapeDays || scrapeDays <= 0) {
      alert("Please enter a valid number of days.");
      return;
    }
  } else {
    oldestPostDate = document.getElementById('analyze-ig-date').value;
    if (!oldestPostDate) {
      alert("Please select a date.");
      return;
    }
  }
  
  const btn = document.getElementById('analyze-ig-btn');
  const statusDiv = document.getElementById('analyze-ig-status');
  
  btn.disabled = true;
  btn.textContent = "Analyzing... (This takes 1-2 minutes)";
  statusDiv.style.display = 'block';
  statusDiv.innerHTML = "⏳ Scraping posts and analyzing visual style, tone, and hashtags... Please wait.";
  statusDiv.style.color = "#6200ea";
  
  try {
    const payload = { 
      instagram_username: username 
    };
    if (scrapeDays) payload.scrape_days = scrapeDays;
    if (oldestPostDate) payload.oldest_post_date = oldestPostDate;

    const response = await fetch(`http://localhost:8000/brands/${currentBrandId}/analyze-instagram`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'X-API-Key': 'poc-key-2024'
      },
      body: JSON.stringify(payload)
    });
    
    if (!response.ok) {
      const errData = await response.json().catch(() => ({}));
      throw new Error(errData.detail || "Request failed with status " + response.status);
    }
    
    const data = await response.json();
    
    statusDiv.style.color = "green";
    statusDiv.innerHTML = `✅ Analysis Complete! Data saved to database and will be injected into future post generations.<br><br>
    <b>Posts Analyzed:</b> ${data.insights.posts_scraped_count || 'N/A'}<br>
    <b>Visual Style:</b> ${data.insights.visual_style}<br>
    <b>Found Tone:</b> ${data.insights.text_tone}<br>
    <b>Top Hashtags:</b> ${data.insights.top_hashtags}`;
    
  } catch (err) {
    console.error("Instagram Analysis Error:", err);
    statusDiv.style.color = "red";
    statusDiv.innerHTML = `❌ Analysis Failed: ${err.message}`;
  } finally {
    btn.disabled = false;
    btn.textContent = "Run Deep Analysis";
  }
}
