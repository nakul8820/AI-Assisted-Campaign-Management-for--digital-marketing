/**
 * Post Detail Drawer Panel Controller
 * Handles the slide-in side drawer, caption tabs, character limits,
 * scoring charts, human-refinements, edit histories, and status updates.
 */

class PostPanelController {
  constructor() {
    this.drawer = document.getElementById('detail-drawer');
    this.overlay = document.getElementById('drawer-overlay');
    this.container = document.getElementById('drawer-panel-content');
    
    this.currentPostId = null;
    this.activeTab = 'primary'; // 'primary' or 'secondary'

    this.initEvents();
  }

  initEvents() {
    // Bind overlay and close button click to hide panel
    this.overlay.addEventListener('click', () => this.close());
    
    // Catch click events inside panel dynamically
    this.container.addEventListener('click', (e) => {
      if (e.target.id === 'close-drawer-btn') {
        this.close();
      }
    });
  }

  open(postId) {
    this.currentPostId = postId;
    this.activeTab = 'primary';
    
    // Open drawer slide animation
    this.overlay.classList.add('active');
    this.drawer.classList.add('open');
    
    this.loadPostDetails();
  }

  close() {
    this.overlay.classList.remove('active');
    this.drawer.classList.remove('open');
    this.currentPostId = null;
  }

  async loadPostDetails() {
    this.container.innerHTML = `
      <div style="display: flex; flex-direction: column; align-items: center; justify-content: center; height: 100%; gap: 12px;">
        <span class="spinner" style="width: 32px; height: 32px;"></span>
        <span style="font-size: 13px; color: var(--text-muted);">Loading post details...</span>
      </div>
    `;

    const posts = AppStore.state.posts || [];
    const post = posts.find(p => p.id === this.currentPostId);

    if (!post) {
      this.container.innerHTML = `
        <div style="padding: 24px; text-align: center;">
          <h3 style="color: var(--red);">Post Not Found</h3>
          <p>The selected post does not exist or was deleted.</p>
          <button class="btn btn-sm" id="close-drawer-btn">Close Panel</button>
        </div>
      `;
      return;
    }

    let caption = null;
    let history = [];

    // Fetch caption details and edit history from API
    try {
      caption = await API.captions.getForPost(this.currentPostId);
    } catch (err) {
      console.warn('No caption found or fetch failed:', err);
    }

    try {
      history = await API.captions.getEditHistory(this.currentPostId);
    } catch (err) {
      console.warn('Failed to load edit history:', err);
    }

    this.render(post, caption, history);
  }

  render(post, caption, history) {
    const escapeHtml = this.escapeHtml.bind(this);
    const platform = post.platform;
    const limit = this.getCharLimit(platform);
    
    // Check which caption is shown based on activeTab
    let captionText = '';
    let langLabel = 'Primary';
    if (caption) {
      if (this.activeTab === 'primary') {
        captionText = caption.caption_primary || '';
        langLabel = caption.language_primary || 'Primary Language';
      } else {
        captionText = caption.caption_secondary || '';
        langLabel = caption.language_secondary || 'Secondary Language';
      }
    }

    const charCount = captionText.length;
    const isOverLimit = charCount > limit;

    // Badges UI
    let statusClass = 'badge-draft';
    if (post.status === 'approved') statusClass = 'badge-approved';
    if (post.status === 'scheduled') statusClass = 'badge-scheduled';
    if (post.status === 'published') statusClass = 'badge-published';

    let platClass = 'badge-ig';
    if (platform.toLowerCase() === 'linkedin') platClass = 'badge-li';
    if (platform.toLowerCase() === 'facebook') platClass = 'badge-fb';

    this.container.innerHTML = `
      <!-- Drawer Header -->
      <div class="panel-header">
        <div class="close-btn" id="close-drawer-btn">&times;</div>
        <div class="panel-header-badges">
          <span class="badge ${platClass}">${platform}</span>
          <span class="badge ${statusClass}">${post.status.toUpperCase()}</span>
          <span class="badge badge-${post.priority.toLowerCase()}">${post.priority.toUpperCase()} PRIORITY</span>
        </div>
        <div class="post-date">Scheduled: ${post.scheduled_date} ${post.scheduled_time ? '@ ' + post.scheduled_time : ''}</div>
      </div>

      <!-- Drawer Body Form -->
      <div class="panel-content-body" style="display: flex; flex-direction: column; gap: var(--space-lg); overflow-y: auto; flex: 1;">
        
        <!-- Editable Idea and Visuals -->
        <div style="display: flex; flex-direction: column; gap: var(--space-md);">
          <div class="input-group" style="margin-bottom: 0;">
            <label for="edit-content-idea">Content Idea / Title</label>
            <input type="text" class="input" id="edit-content-idea" value="${this.escapeHtml(post.content_idea || '')}">
          </div>

          <div class="input-group" style="margin-bottom: 0;">
            <label for="edit-hook-suggestion">Hook Suggestion</label>
            <textarea class="textarea" id="edit-hook-suggestion" rows="2">${this.escapeHtml(post.hook_suggestion || '')}</textarea>
          </div>

          <div class="input-group" style="margin-bottom: 0;">
            <label for="edit-visual-direction">Visual Direction / Creative Brief</label>
            <textarea class="textarea" id="edit-visual-direction" rows="2">${this.escapeHtml(post.visual_direction || '')}</textarea>
          </div>

          <button class="btn btn-sm btn-ghost" id="save-details-btn" style="align-self: flex-end; border: 1px solid var(--border);">
            Save Content Details
          </button>
        </div>

        <div class="divider"></div>

        <!-- AI Captions Panel -->
        <div>
          <div class="panel-section-title">AI Copywriting Suggestions</div>
          
          ${caption ? `
            <!-- Tabs -->
            <div class="tab-container">
              <div class="tab ${this.activeTab === 'primary' ? 'active' : ''}" data-tab="primary">
                ${caption.language_primary || 'Primary Language'}
              </div>
              ${caption.caption_secondary ? `
                <div class="tab ${this.activeTab === 'secondary' ? 'active' : ''}" data-tab="secondary">
                  ${caption.language_secondary || 'Local / Translated'}
                </div>
              ` : ''}
            </div>

            <!-- Preview Box -->
            <textarea class="caption-preview-box" id="caption-text-area" style="resize: vertical; font-family: inherit;">${captionText}</textarea>
            <div class="char-limit-indicator ${isOverLimit ? 'error' : ''}" id="char-counter">
              ${charCount} / ${limit} characters
            </div>

            <!-- Suggestion chips -->
            <div class="suggestion-chips" id="refine-chips-container">
              <span class="chip" data-instruction="Make shorter">Make shorter</span>
              <span class="chip" data-instruction="More formal">More formal</span>
              <span class="chip" data-instruction="Add emojis">Add emojis</span>
              <span class="chip" data-instruction="Stronger Call to Action">Stronger CTA</span>
            </div>

            <!-- Refine controls -->
            <div style="display: flex; gap: var(--space-xs); margin-top: var(--space-md);">
              <input type="text" class="input" id="refine-instruction-input" placeholder="Refinement instruction (e.g. make it punchier)..." style="flex: 1;">
              <button class="btn btn-primary" id="refine-caption-btn">Refine</button>
            </div>
            
            <div style="text-align: right; margin-top: var(--space-sm);">
              <button class="btn btn-sm btn-ghost" id="regenerate-concept-btn" title="Rewrite the entire concept & copy using a instruction">
                Rewrite Concept via AI
              </button>
            </div>
          ` : `
            <div class="amber-box" style="margin-bottom: var(--space-md);">
              No caption copy has been generated for this post yet. Let Gemini draft one based on the brand's voice parameters.
            </div>
            <button class="btn btn-primary" id="generate-caption-btn" style="width: 100%;">
              Generate Caption via Gemini
            </button>
          `}
        </div>

        <!-- Scoring metrics (Only show if caption exists) -->
        ${caption ? `
          <div class="divider"></div>
          <div>
            <div class="panel-section-title">Copy Evaluation & Insights</div>
            
            <div class="overall-score-container">
              <span class="overall-score-title">Brand Voice Match</span>
              <span class="overall-score-badge ${this.getScoreColorClass(caption.engagement_score.overall)}">
                ${caption.engagement_score.overall}/10
              </span>
            </div>

            <!-- Individual scores -->
            ${this.renderScoreRow('Hook Strength', caption.engagement_score.hook_strength)}
            ${this.renderScoreRow('Readability', caption.engagement_score.readability)}
            ${this.renderScoreRow('Local Relevance', caption.engagement_score.local_relevance)}
            ${this.renderScoreRow('CTA Clarity', caption.engagement_score.cta_clarity)}
            ${this.renderScoreRow('Brand Voice Match', caption.engagement_score.brand_voice_match)}

            <div class="amber-box" style="margin-top: var(--space-md);">
              <strong>Optimization tip:</strong> ${escapeHtml(caption.improvement_tip || 'No tips generated.')}
            </div>
          </div>

          <!-- Hashtags -->
          <div class="divider"></div>
          <div>
            <div class="panel-section-title">Hashtag Clusters</div>
            
            <div class="hashtag-tier-group">
              <div class="hashtag-tier-title">Tier 1: Industry-wide relevance</div>
              <div class="pills-list">
                ${caption.hashtags_tier1.map(h => `<span class="hashtag-pill tier-1">${escapeHtml(h)}</span>`).join('') || '<span style="font-size: 11px; color: var(--text-faint);">None</span>'}
              </div>
            </div>

            <div class="hashtag-tier-group" style="margin-top: var(--space-sm);">
              <div class="hashtag-tier-title">Tier 2: Community & niches</div>
              <div class="pills-list">
                ${caption.hashtags_tier2.map(h => `<span class="hashtag-pill tier-2">${escapeHtml(h)}</span>`).join('') || '<span style="font-size: 11px; color: var(--text-faint);">None</span>'}
              </div>
            </div>

            <div class="hashtag-tier-group" style="margin-top: var(--space-sm);">
              <div class="hashtag-tier-title">Tier 3: Brand & Campaign specifics</div>
              <div class="pills-list">
                ${caption.hashtags_tier3.map(h => `<span class="hashtag-pill tier-3">${escapeHtml(h)}</span>`).join('') || '<span style="font-size: 11px; color: var(--text-faint);">None</span>'}
              </div>
            </div>
          </div>
        ` : ''}

        <!-- Edit History -->
        ${history.length > 0 ? `
          <div class="divider"></div>
          <div>
            <div class="panel-section-title">Human Edit History</div>
            <div class="edit-history-list">
              ${history.map(item => `
                <div class="history-item">
                  <div class="history-item-header">
                    <span>${escapeHtml(item.platform)} Edit</span>
                    <span>${new Date(item.edit_timestamp).toLocaleDateString()}</span>
                  </div>
                  ${item.edit_instruction ? `<div class="history-instruction">"${escapeHtml(item.edit_instruction)}"</div>` : ''}
                  <div class="history-caption">${escapeHtml(item.edited_caption)}</div>
                  <div style="font-size: 10px; color: var(--text-faint); margin-top: 4px; text-align: right;">
                    Length: ${item.original_length} &rarr; ${item.edited_length} characters
                  </div>
                </div>
              `).join('')}
            </div>
          </div>
        ` : ''}

      </div>

      <!-- Drawer Footer Actions -->
      <div class="panel-footer-actions" style="display: flex; flex-direction: column; gap: var(--space-sm);">
        ${post.status !== 'approved' ? `
          <button class="btn btn-primary" id="approve-post-btn" style="width: 100%;">
            Approve Post Schedule
          </button>
        ` : `
          <button class="btn btn-danger" id="reject-post-btn" style="width: 100%;">
            Revert to Draft Status
          </button>
        `}
        <button class="btn" id="delete-post-btn" style="background-color: var(--red-dim); color: var(--red); padding: 0 16px; border-radius: var(--radius); font-size: 13px; width: 100%; border: none;" title="Delete Post">
          Delete Post
        </button>
      </div>
    `;

    this.bindActionEvents(post, caption);
  }

  bindActionEvents(post, caption) {
    // 1. Details edits save button
    const saveDetailsBtn = document.getElementById('save-details-btn');
    if (saveDetailsBtn) {
      saveDetailsBtn.addEventListener('click', async () => {
        const idea = document.getElementById('edit-content-idea').value.trim();
        const hook = document.getElementById('edit-hook-suggestion').value.trim();
        const visual = document.getElementById('edit-visual-direction').value.trim();

        saveDetailsBtn.disabled = true;
        saveDetailsBtn.textContent = 'Saving...';

        try {
          const updated = await API.posts.edit(post.id, {
            content_idea: idea,
            hook_suggestion: hook,
            visual_direction: visual
          });

          // Sync local state posts list
          const posts = [...AppStore.state.posts];
          const index = posts.findIndex(p => p.id === post.id);
          if (index !== -1) {
            posts[index] = updated;
            AppStore.setPosts(posts);
          }

          AppStore.showToast('Post details updated successfully!', 'success');
          // Reload panel content to sync view
          this.loadPostDetails();
        } catch (err) {
          saveDetailsBtn.disabled = false;
          saveDetailsBtn.textContent = 'Save Content Details';
          AppStore.showToast(`Update failed: ${err.message}`, 'error');
        }
      });
      
      // Auto-save on blur for the 3 metadata fields
      ['edit-content-idea', 'edit-hook-suggestion', 'edit-visual-direction'].forEach(id => {
        const el = document.getElementById(id);
        if (el) {
          el.addEventListener('blur', () => {
            // Only save if the value actually changed
            const currentIdea = document.getElementById('edit-content-idea').value.trim();
            const currentHook = document.getElementById('edit-hook-suggestion').value.trim();
            const currentVisual = document.getElementById('edit-visual-direction').value.trim();
            
            if (currentIdea !== (post.content_idea || '') || 
                currentHook !== (post.hook_suggestion || '') || 
                currentVisual !== (post.visual_direction || '')) {
              saveDetailsBtn.click();
            }
          });
        }
      });
    }

    // 2. Language tabs toggler
    const tabs = this.container.querySelectorAll('.tab');
    tabs.forEach(tab => {
      tab.addEventListener('click', () => {
        this.activeTab = tab.getAttribute('data-tab');
        this.render(post, caption, null); // refresh layout
        // Re-load full state to get edit histories
        this.loadPostDetails();
      });
    });

    // 3. Caption refinement input key listener for character counter
    const captionTextArea = document.getElementById('caption-text-area');
    if (captionTextArea) {
      captionTextArea.addEventListener('input', (e) => {
        const val = e.target.value;
        const count = val.length;
        const limit = this.getCharLimit(post.platform);
        const indicator = document.getElementById('char-counter');
        
        indicator.textContent = `${count} / ${limit} characters`;
        if (count > limit) {
          indicator.classList.add('error');
        } else {
          indicator.classList.remove('error');
        }
      });

      // Save caption edit locally in DB when clicking blur (out of focus)
      captionTextArea.addEventListener('blur', async (e) => {
        const newCaption = e.target.value;
        
        // Check if there was actually a change
        let oldText = this.activeTab === 'primary' ? caption.caption_primary : caption.caption_secondary;
        if (newCaption !== oldText) {
          try {
            // Save in post edits db
            const payload = {
              original_caption: oldText,
              edited_caption: newCaption,
              platform: post.platform,
              edit_instruction: 'Manual human edit'
            };

            // In our PUT /posts/{post_id}/edit endpoint, let's submit updates
            const updateField = this.activeTab === 'primary' ? { caption_primary: newCaption } : { caption_secondary: newCaption };
            const updated = await API.posts.edit(post.id, updateField);

            // Sync state
            const posts = [...AppStore.state.posts];
            const idx = posts.findIndex(p => p.id === post.id);
            if (idx !== -1) {
              posts[idx] = updated;
              AppStore.setPosts(posts);
            }

            AppStore.showToast('Manual edits saved successfully.', 'success');
            // Refresh history
            this.loadPostDetails();
          } catch (err) {
            AppStore.showToast(`Failed to save manual edits: ${err.message}`, 'error');
          }
        }
      });
    }

    // 4. Instruction chips listeners
    const chips = this.container.querySelectorAll('.chip');
    chips.forEach(chip => {
      chip.addEventListener('click', () => {
        const input = document.getElementById('refine-instruction-input');
        if (input) {
          input.value = chip.getAttribute('data-instruction');
          input.focus();
        }
      });
    });

    // 5. Refine caption submit button
    const refineBtn = document.getElementById('refine-caption-btn');
    if (refineBtn) {
      refineBtn.addEventListener('click', async () => {
        const input = document.getElementById('refine-instruction-input');
        const instruction = input.value.trim();
        if (!instruction) {
          AppStore.showToast('Please type or select a refinement instruction.', 'warning');
          return;
        }

        refineBtn.disabled = true;
        refineBtn.innerHTML = 'Refining... <span class="spinner" style="width:12px; height:12px;"></span>';

        const creativityVal = parseInt(document.getElementById('post-creativity').value, 10) || 0;
        try {
          // Trigger caption refinement (which saves history in background)
          const response = await API.captions.refine(post.id, instruction, creativityVal);
          
          // Re-update backend status and posts details (sync hook/captions)
          const posts = [...AppStore.state.posts];
          const idx = posts.findIndex(p => p.id === post.id);
          if (idx !== -1) {
            // Refine also updates posts tables captions parameters
            posts[idx].caption_primary = response.caption_primary;
            posts[idx].caption_secondary = response.caption_secondary;
            posts[idx].hashtags_tier1 = response.hashtags_tier1;
            posts[idx].hashtags_tier2 = response.hashtags_tier2;
            posts[idx].hashtags_tier3 = response.hashtags_tier3;
            posts[idx].cta = response.cta;
            posts[idx].character_count = response.character_count;
            posts[idx].improvement_tip = response.improvement_tip;
            posts[idx].engagement_score = response.engagement_score;
            AppStore.setPosts(posts);
          }

          AppStore.showToast('Caption refined successfully!', 'success');
          this.loadPostDetails();
        } catch (err) {
          refineBtn.disabled = false;
          refineBtn.textContent = 'Refine';
          AppStore.showToast(`Refining failed: ${err.message}`, 'error');
        }
      });
    }

    // 6. Rewrite entire concept via AI
    const regenConceptBtn = document.getElementById('regenerate-concept-btn');
    if (regenConceptBtn) {
      regenConceptBtn.addEventListener('click', async () => {
        const input = document.getElementById('refine-instruction-input');
        const instruction = input ? input.value.trim() : '';

        regenConceptBtn.disabled = true;
        regenConceptBtn.textContent = 'Rewriting...';

        try {
          const updatedPost = await API.calendar.regeneratePostIdea(post.id, instruction);
          
          // Sync state
          const posts = [...AppStore.state.posts];
          const idx = posts.findIndex(p => p.id === post.id);
          if (idx !== -1) {
            posts[idx] = updatedPost;
            AppStore.setPosts(posts);
          }

          AppStore.showToast('Concept rewritten successfully! Generating new captions...', 'success');
          
          // Wait briefly, then trigger caption generate in background to update
          await API.captions.generate(post.id, true);
          
          this.loadPostDetails();
        } catch (err) {
          regenConceptBtn.disabled = false;
          regenConceptBtn.textContent = 'Rewrite Concept via AI';
          AppStore.showToast(`Concept rewrite failed: ${err.message}`, 'error');
        }
      });
    }

    // 7. Generate caption (if empty)
    const generateCaptionBtn = document.getElementById('generate-caption-btn');
    if (generateCaptionBtn) {
      generateCaptionBtn.addEventListener('click', async () => {
        generateCaptionBtn.disabled = true;
        generateCaptionBtn.innerHTML = 'Generating... <span class="spinner" style="width:12px; height:12px;"></span>';

        try {
          const response = await API.captions.generate(post.id, true);
          
          // Sync state
          const posts = [...AppStore.state.posts];
          const idx = posts.findIndex(p => p.id === post.id);
          if (idx !== -1) {
            posts[idx].caption_primary = response.caption_primary;
            posts[idx].caption_secondary = response.caption_secondary;
            posts[idx].hashtags_tier1 = response.hashtags_tier1;
            posts[idx].hashtags_tier2 = response.hashtags_tier2;
            posts[idx].hashtags_tier3 = response.hashtags_tier3;
            posts[idx].cta = response.cta;
            posts[idx].character_count = response.character_count;
            posts[idx].improvement_tip = response.improvement_tip;
            posts[idx].engagement_score = response.engagement_score;
            AppStore.setPosts(posts);
          }

          AppStore.showToast('Caption generated successfully!', 'success');
          this.loadPostDetails();
        } catch (err) {
          generateCaptionBtn.disabled = false;
          generateCaptionBtn.textContent = 'Generate Caption via Gemini';
          AppStore.showToast(`Generation failed: ${err.message}`, 'error');
        }
      });
    }

    // 8. Approve Post
    const approveBtn = document.getElementById('approve-post-btn');
    if (approveBtn) {
      approveBtn.addEventListener('click', async () => {
        approveBtn.disabled = true;
        try {
          const updated = await API.posts.approve(post.id);
          
          // Sync state
          const posts = [...AppStore.state.posts];
          const idx = posts.findIndex(p => p.id === post.id);
          if (idx !== -1) {
            posts[idx] = updated;
            AppStore.setPosts(posts);
          }

          AppStore.showToast('Post schedule approved!', 'success');
          this.loadPostDetails();
        } catch (err) {
          approveBtn.disabled = false;
          AppStore.showToast(`Approval failed: ${err.message}`, 'error');
        }
      });
    }

    // 9. Reject Post
    const rejectBtn = document.getElementById('reject-post-btn');
    if (rejectBtn) {
      rejectBtn.addEventListener('click', async () => {
        rejectBtn.disabled = true;
        try {
          const updated = await API.posts.reject(post.id);
          
          // Sync state
          const posts = [...AppStore.state.posts];
          const idx = posts.findIndex(p => p.id === post.id);
          if (idx !== -1) {
            posts[idx] = updated;
            AppStore.setPosts(posts);
          }

          AppStore.showToast('Reverted post status to Draft.', 'info');
          this.loadPostDetails();
        } catch (err) {
          rejectBtn.disabled = false;
          AppStore.showToast(`Failed to revert: ${err.message}`, 'error');
        }
      });
    }

    // 10. Delete Post
    const deleteBtn = document.getElementById('delete-post-btn');
    if (deleteBtn) {
      deleteBtn.addEventListener('click', async () => {
        if (!confirm('Are you sure you want to permanently delete this post?')) return;
        deleteBtn.disabled = true;
        try {
          await API.posts.delete(post.id);
          
          // Sync state
          const posts = AppStore.state.posts.filter(p => p.id !== post.id);
          AppStore.setPosts(posts);

          AppStore.showToast('Post deleted successfully!', 'success');
          this.close();
        } catch (err) {
          deleteBtn.disabled = false;
          AppStore.showToast(`Failed to delete: ${err.message}`, 'error');
        }
      });
    }
  }

  // --- SCORE METRICS CONVERTER ---
  renderScoreRow(label, score) {
    const percent = score * 10;
    const colorClass = this.getScoreColorClass(score);

    return `
      <div class="score-row">
        <div class="score-row-info">
          <span>${label}</span>
          <span>${score}/10</span>
        </div>
        <div class="score-bar-track">
          <div class="score-bar-fill score-fill ${colorClass}" style="width: ${percent}%;"></div>
        </div>
      </div>
    `;
  }

  getScoreColorClass(score) {
    if (score < 5) return 'red';
    if (score < 8) return 'yellow';
    return 'green';
  }

  getCharLimit(platform) {
    switch (platform.toLowerCase()) {
      case 'instagram': return 2200;
      case 'linkedin': return 3000;
      case 'facebook': return 5000;
      default: return 2000;
    }
  }

  escapeHtml(str) {
    if (!str) return '';
    return str
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#039;");
  }
}

// Instantiate and expose globally
window.PostPanel = new PostPanelController();
