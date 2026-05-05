/**
 * ═══════════════════════════════════════════════════════════════════════════
 *                 BEE AI TEXT-TO-SPEECH MODULE
 *              Enhanced widget with voice output functionality
 * ═══════════════════════════════════════════════════════════════════════════
 *
 * FEATURES:
 * ✅ OpenAI TTS API (high quality, server-side)
 * ✅ Web Speech API (instant, browser-based fallback)
 * ✅ Voice selection (alloy, echo, fable, onyx, nova, shimmer)
 * ✅ Playback controls (play, pause, stop, volume, speed)
 * ✅ Auto-play option
 * ✅ User preferences (saved per user)
 * ✅ Audio caching
 *
 * USAGE:
 * new BeeAITTS(widgetInstance);
 */

const BeeAITTS = class {
    constructor(widget) {
        this.widget = widget;
        this.ttsEnabled = false;
        this.currentAudio = null;
        this.isPlaying = false;
        this.autoPlay = false;
        this.voice = "alloy";
        this.audioCache = new Map();
        this.supportsBrowserAPI = this._checkBrowserSupport();
        this._init();
    }

    /**
     * Initialize TTS functionality
     */
    _init() {
        this._loadSettings();
        this._setupAudioPlayer();
        this._bindEvents();
    }

    /**
     * Check browser support for Web Speech API
     */
    _checkBrowserSupport() {
        const SpeechSynthesisUtterance = window.SpeechSynthesisUtterance;
        return !!SpeechSynthesisUtterance;
    }

    /**
     * Load TTS settings from server
     */
    _loadSettings() {
        frappe.call({
            method: "bee_ai.api.get_user_tts_settings",
            callback: (r) => {
                if (r.message) {
                    this.ttsEnabled = r.message.tts_enabled || false;
                    this.voice = r.message.tts_voice || "alloy";
                    this._updateTTSUI();
                }
            }
        });
    }

    /**
     * Setup audio player UI
     */
    _setupAudioPlayer() {
        // Create audio player HTML (hidden by default)
        const playerHTML = `
            <div id="bee-audio-player" style="display:none; margin-top:8px;">
                <div style="display:flex; align-items:center; gap:8px; padding:8px; background:rgba(255,255,255,.08); border-radius:8px;">
                    <button id="bee-audio-play" title="Play" style="background:none; border:none; cursor:pointer; font-size:16px; width:28px; height:28px; display:flex; align-items:center; justify-content:center; border-radius:4px; transition:.2s;">
                        🔊
                    </button>
                    <div style="flex:1; height:4px; background:rgba(255,255,255,.2); border-radius:2px; position:relative;">
                        <div id="bee-audio-progress" style="height:100%; background:#7c3aed; border-radius:2px; width:0%; transition:width .1s;"></div>
                    </div>
                    <span id="bee-audio-time" style="font-size:11px; color:rgba(255,255,255,.4); min-width:40px; text-align:right;">0:00</span>
                    <button id="bee-audio-close" title="Close" style="background:none; border:none; cursor:pointer; font-size:14px; color:rgba(255,255,255,.4); padding:4px; transition:.2s;">
                        ✕
                    </button>
                </div>
            </div>
        `;

        // Insert into DOM (after chat area)
        if (!document.getElementById("bee-audio-player")) {
            const insertPoint = document.querySelector("#bee-chat");
            if (insertPoint) {
                insertPoint.insertAdjacentHTML("afterend", playerHTML);
            }
        }
    }

    /**
     * Setup event listeners
     */
    _bindEvents() {
        const s = this;

        // Play/Pause button
        $(document).on("click", "#bee-audio-play", function() {
            if (s.isPlaying) {
                s._pause();
            } else {
                s._play();
            }
        });

        // Close button
        $(document).on("click", "#bee-audio-close", function() {
            s._stop();
        });

        // Update progress as audio plays
        if (this.currentAudio) {
            this.currentAudio.addEventListener("timeupdate", () => {
                s._updateProgress();
            });

            this.currentAudio.addEventListener("ended", () => {
                s._stop();
            });
        }
    }

    /**
     * Synthesize text and play audio
     */
    synthesizeAndPlay(text) {
        if (!this.ttsEnabled || !text) {
            return;
        }

        // Check cache first
        const cacheKey = `${text}:${this.voice}`;
        if (this.audioCache.has(cacheKey)) {
            this._playAudio(this.audioCache.get(cacheKey));
            return;
        }

        // Show loading state
        this._showLoadingState("Generating audio...");

        frappe.call({
            method: "bee_ai.api.synthesize_with_fallback",
            args: {
                text: text,
                voice: this.voice
            },
            callback: (r) => {
                if (r.message) {
                    if (r.message.use_browser_api) {
                        // Use browser Web Speech API
                        this._useBrowserTTS(text);
                    } else if (r.message.audio) {
                        // Use OpenAI API audio
                        this.audioCache.set(cacheKey, r.message.audio);
                        this._playAudio(r.message.audio);
                    } else if (r.message.error) {
                        // Fallback to browser API
                        this._useBrowserTTS(text);
                    }
                }
            },
            error: (err) => {
                console.error("TTS Error:", err);
                // Fallback to browser API on error
                this._useBrowserTTS(text);
            }
        });
    }

    /**
     * Use browser Web Speech API for TTS
     */
    _useBrowserTTS(text) {
        if (!this.supportsBrowserAPI) {
            frappe.show_alert({
                message: __("Text-to-speech not supported in your browser"),
                indicator: "orange"
            });
            return;
        }

        // Cancel any existing speech
        if (window.speechSynthesis.speaking) {
            window.speechSynthesis.cancel();
        }

        const utterance = new SpeechSynthesisUtterance(text);

        // Map our voices to browser voices
        const voiceMap = {
            "alloy": { pitch: 1.0, rate: 1.0 },
            "echo": { pitch: 1.1, rate: 0.95 },
            "fable": { pitch: 0.95, rate: 1.05 },
            "onyx": { pitch: 0.85, rate: 0.95 },
            "nova": { pitch: 1.2, rate: 1.05 },
            "shimmer": { pitch: 1.15, rate: 1.0 }
        };

        const voiceConfig = voiceMap[this.voice] || voiceMap.alloy;
        utterance.pitch = voiceConfig.pitch;
        utterance.rate = voiceConfig.rate;
        utterance.lang = this.widget.theme; // Use user's language if available

        utterance.onstart = () => {
            this.isPlaying = true;
            $("#bee-audio-player").show();
            this._updatePlayButton();
        };

        utterance.onend = () => {
            this._stop();
        };

        utterance.onerror = (event) => {
            console.error("Speech synthesis error:", event);
            this._stop();
        };

        window.speechSynthesis.speak(utterance);
        
        // Show player
        $("#bee-audio-player").show();
        this.isPlaying = true;
        this._updatePlayButton();
    }

    /**
     * Play audio from OpenAI
     */
    _playAudio(audioData) {
        // Hide loading state
        $("#bee-audio-player").show();

        // Create or reuse audio element
        if (!this.currentAudio) {
            this.currentAudio = new Audio();
            this.currentAudio.addEventListener("timeupdate", () => this._updateProgress());
            this.currentAudio.addEventListener("ended", () => this._stop());
        }

        this.currentAudio.src = audioData;
        this.currentAudio.play();

        this.isPlaying = true;
        this._updatePlayButton();
    }

    /**
     * Play audio
     */
    _play() {
        if (this.currentAudio) {
            this.currentAudio.play();
            this.isPlaying = true;
            this._updatePlayButton();
        }
    }

    /**
     * Pause audio
     */
    _pause() {
        if (this.currentAudio) {
            this.currentAudio.pause();
            this.isPlaying = false;
            this._updatePlayButton();
        } else if (window.speechSynthesis.speaking) {
            window.speechSynthesis.pause();
            this.isPlaying = false;
            this._updatePlayButton();
        }
    }

    /**
     * Stop audio
     */
    _stop() {
        if (this.currentAudio) {
            this.currentAudio.pause();
            this.currentAudio.currentTime = 0;
        }

        if (window.speechSynthesis.speaking) {
            window.speechSynthesis.cancel();
        }

        this.isPlaying = false;
        $("#bee-audio-player").hide();
        this._updatePlayButton();
    }

    /**
     * Update play button UI
     */
    _updatePlayButton() {
        const btn = $("#bee-audio-play");
        if (this.isPlaying) {
            btn.text("⏸");
        } else {
            btn.text("🔊");
        }
    }

    /**
     * Update progress bar
     */
    _updateProgress() {
        if (!this.currentAudio || !this.currentAudio.duration) {
            return;
        }

        const percent = (this.currentAudio.currentTime / this.currentAudio.duration) * 100;
        $("#bee-audio-progress").css("width", percent + "%");

        // Update time display
        const current = this._formatTime(this.currentAudio.currentTime);
        const duration = this._formatTime(this.currentAudio.duration);
        $("#bee-audio-time").text(`${current} / ${duration}`);
    }

    /**
     * Format time for display
     */
    _formatTime(seconds) {
        if (!seconds || isNaN(seconds)) return "0:00";
        const mins = Math.floor(seconds / 60);
        const secs = Math.floor(seconds % 60);
        return `${mins}:${secs.toString().padStart(2, "0")}`;
    }

    /**
     * Show loading state
     */
    _showLoadingState(message) {
        $("#bee-audio-player").show();
        $("#bee-audio-play").text("⏳");
    }

    /**
     * Update TTS UI based on settings
     */
    _updateTTSUI() {
        if (this.ttsEnabled) {
            // Show TTS indicator in settings
            console.log("✅ Text-to-speech enabled with voice:", this.voice);
        }
    }

    /**
     * Save voice preference
     */
    saveVoicePreference(voice) {
        frappe.call({
            method: "bee_ai.api.save_user_tts_preference",
            args: { voice: voice },
            callback: (r) => {
                if (r.message && r.message.success) {
                    this.voice = voice;
                    frappe.show_alert({
                        message: __(`Voice changed to ${voice}`),
                        indicator: "green"
                    });
                }
            }
        });
    }

    /**
     * Toggle TTS on/off
     */
    toggleTTS(enabled) {
        frappe.call({
            method: "bee_ai.api.toggle_tts",
            args: { enabled: enabled },
            callback: (r) => {
                if (r.message && r.message.success) {
                    this.ttsEnabled = enabled;
                    frappe.show_alert({
                        message: __(r.message.message),
                        indicator: "green"
                    });
                }
            }
        });
    }
};

// Integrate TTS into bee_widget.js
// Add to bee_ai.Widget constructor after theme initialization:
/*

    // Initialize TTS
    this.tts = new BeeAITTS(this);

Then in _addBubble method after creating bot message:

    // Auto-play TTS for bot responses
    if (type === "bot" && !isErr && this.tts.ttsEnabled) {
        setTimeout(() => {
            this.tts.synthesizeAndPlay(text);
        }, 500);
    }

*/