/* ═══════════════════════════════════════════════════════════
   bee AI Widget (v3 - ENHANCED)  •  bee_widget.js
   
   Features:
   - Light/Dark theme toggle (saved to Frappe)
   - Export chat as PDF/TXT
   - Voice input (speech-to-text)
   - Voice output (text-to-speech)
   - Keyboard shortcuts
   - Settings panel
═══════════════════════════════════════════════════════════ */

frappe.provide("bee_ai");

bee_ai.Widget = class {
	constructor() {
		this.isOpen = false;
		this.sidebarOpen = false;
		this.sessionId = null;
		this.sessionTitle = "New Chat";
		this.sessionList = [];
		this.busy = false;
		this.chatHistory = [];
		this.theme = "dark"; // 'dark' or 'light'
		this.voiceEnabled = false;
		this.isListening = false;
		this.tableIdCount = 0;
		this._init();
		// Initialize TTS
		if (typeof window.BeeAITTS !== "undefined") {
			this.tts = new window.BeeAITTS(this);
		}
	}

	/* ── Bootstrap ─────────────────────────────── */

	_init() {
		frappe.after_ajax(() => {
			if (!frappe.session || frappe.session.user === "Guest") return;
			//this._loadTheme();
			this._render();
			this._bind();
			this._loadSessions();
			this._setupKeyboardShortcuts();
			this._initVoice();
		});
	}

	/* ── Theme Management ─────────────────────────── */

	_loadTheme() {
		// Load theme from user preferences
		frappe.call({
			method: "frappe.client.get",
			args: {
				doctype: "User",
				name: frappe.session.user,
				fields: ["name", "bee_ai_theme", "bee_ai_voice_enabled"]
			},
			async: false,
			callback: (r) => {
				if (r.message) {
					this.theme = r.message.bee_ai_theme || "dark";
					this.voiceEnabled = r.message.bee_ai_voice_enabled || false;
				}
			}
		});
		this._applyTheme();
	}

	_applyTheme() {
		const html = document.documentElement;
		if (this.theme === "light") {
			html.setAttribute("data-bee-theme", "light");
		} else {
			html.removeAttribute("data-bee-theme");
		}
	}

	_toggleTheme() {
		this.theme = this.theme === "dark" ? "light" : "dark";
		this._applyTheme();
		this._saveThemePreference();
		this._updateThemeUI();
	}

	_setTheme(themeName) {
		this.theme = themeName;
		this._applyTheme();
		this._saveThemePreference();
		this._updateThemeUI();
	}

	_saveThemePreference() {
		frappe.call({
			method: "frappe.client.set_value",
			args: {
				doctype: "User",
				name: frappe.session.user,
				fieldname: "bee_ai_theme",
				value: this.theme
			},
			async: true
		});
	}

	_updateThemeUI() {
		$(".bee-theme-option").removeClass("active");
		$(`.bee-theme-option[data-theme="${this.theme}"]`).addClass("active");
	}

	/* ── Render ─────────────────────────────────── */

	_render() {
		$("#bee-fab, #bee-panel, #bee-settings").remove();
		const name = (frappe.session.user_fullname || "there").split(" ")[0];
		const greeting = this._greeting();

		$("body").append(`	
		<button id="bee-fab" title="bee AI">
			<img src="https://tzu-uat.m.frappe.cloud/files/logo%20mark.png" alt="AI" style="width:35px; height:35px;">
		</button>

		<div id="bee-panel">
			<!-- Sidebar: chat history -->
			<div id="bee-sidebar">
				<div class="bee-sb-head">
					<span class="bee-sb-label">History</span>
					<button class="bee-new-btn" id="bee-new-from-sb">+ New</button>
				</div>
				<div class="bee-session-list" id="bee-session-list">
					<div class="bee-loading-msg" style="padding:20px 0">
						<div class="bee-spinner"></div>
					</div>
				</div>
			</div>

			<!-- Main chat column -->
			<div id="bee-main">
				<!-- Header -->
				<div class="bee-header">
					<button class="bee-hbtn" id="bee-toggle-sb" title="History [Ctrl+H]">
						${this._ico("history")}
					</button>
					<div class="bee-hcenter">
						<div class="bee-dot"></div> 
						<div>
							<div class="bee-htitle">Bee AI</div>
							<div class="bee-hsubtitle" id="bee-session-label">New Chat</div>
						</div>
					</div>
					<div class="bee-hactions">
						<button class="bee-hbtn" id="bee-settings-btn" title="Settings [Ctrl+,]">${this._ico("settings")}</button>
						<button class="bee-hbtn" id="bee-maximize-btn" title="Toggle Half Screen">${this._ico("maximize")}</button>
						<button class="bee-hbtn" id="bee-clear-btn" title="Clear chat [Ctrl+K]">${this._ico("trash")}</button>
						<button class="bee-hbtn" id="bee-new-btn"   title="New chat [Ctrl+N]">${this._ico("edit")}</button>
						<button class="bee-hbtn" id="bee-close"     title="Close [Esc]">${this._ico("close")}</button>
					</div>
				</div>

				<!-- Welcome screen -->
				<div id="bee-welcome">
					<div class="bee-avatar">${this._ico("star")}</div>
					<div class="bee-greeting">Good ${greeting}, <b>${frappe.utils.escape_html(name)}</b></div>
					<div class="bee-subtext">What would you like to explore today?</div>
				</div>

				<!-- Quick action cards -->
				<div id="bee-actions">
					${this._card("analyze", "bar", "Analyze Data", "Reports &amp; Insights")}
					${this._card("create", "doc", "Create Docs", "Orders, Invoices &amp; more")}
					${this._card("search", "search", "Search", "Find anything fast")}
					${this._card("learn", "help", "Learn", "How-to &amp; guides")}
				</div>

				<!-- Chat messages -->
				<div id="bee-chat"></div>

				<!-- Input bar -->
				<div class="bee-input-bar">
					<textarea id="bee-input" placeholder="Message bee AI…" rows="1"></textarea>
					<button id="bee-voice-btn" title="Voice input [Ctrl+;]">${this._ico("mic")}</button>
					<button id="bee-send">${this._ico("send")}</button>
				</div>
			</div>
		</div>

		<!-- Settings Panel -->
		<div id="bee-settings">
			<div class="bee-settings-header">
				<div class="bee-settings-title">Settings</div>
				<button class="bee-hbtn" id="bee-settings-close" title="Close">${this._ico("close")}</button>
			</div>
			<div class="bee-settings-content">
				<!-- Theme Selection -->
				<div class="bee-setting-group">
					<label class="bee-setting-label">Theme</label>
					<div class="bee-theme-selector">
						<button class="bee-theme-option active" data-theme="dark">🌙 Dark</button>
						<button class="bee-theme-option" data-theme="light">☀️ Light</button>
					</div>
				</div>

				<!-- Voice Settings -->
				<div class="bee-setting-group">
					<label class="bee-setting-label">Voice</label>
					<div class="bee-toggle-switch">
						<span class="bee-toggle-label">Enable Voice Input</span>
						<button class="bee-checkbox" id="bee-voice-toggle"></button>
					</div>
				</div>

				<!-- Export -->
				<div class="bee-setting-group">
					<label class="bee-setting-label">Export</label>
					<div class="bee-action-buttons" style="display:flex; flex-direction:column; gap:8px;">
						<button class="bee-export-btn" id="bee-export-txt" style="display:flex; align-items:center; width:100%; gap:8px; padding:8px 12px; background:rgba(255,255,255,0.05); border:1px solid rgba(255,255,255,0.1); border-radius:6px; color:inherit; cursor:pointer; font-size:13px; text-align:left;">
							${this._ico("doc")} <span style="flex-grow:1;">Export as TXT</span>
						</button>
						<button class="bee-export-btn" id="bee-export-pdf" style="display:flex; align-items:center; width:100%; gap:8px; padding:8px 12px; background:rgba(255,255,255,0.05); border:1px solid rgba(255,255,255,0.1); border-radius:6px; color:inherit; cursor:pointer; font-size:13px; text-align:left;">
							${this._ico("doc")} <span style="flex-grow:1;">Export as PDF</span>
						</button>
					</div>
				</div>

				<!-- Keyboard Shortcuts -->
				<div class="bee-setting-group">
					<label class="bee-setting-label">Help</label>
					<button class="bee-shortcuts-btn" id="bee-show-shortcuts" style="display:flex; align-items:center; width:100%; gap:8px; padding:8px 12px; background:rgba(255,255,255,0.05); border:1px solid rgba(255,255,255,0.1); border-radius:6px; color:inherit; cursor:pointer; font-size:13px; text-align:left;">
						${this._ico("help")} <span style="flex-grow:1;">Keyboard Shortcuts</span>
					</button>
				</div>
			</div>
		</div>

		<!-- Shortcuts Modal -->
		<div id="bee-shortcuts-modal">
			<div class="bee-shortcuts-content">
				<div class="bee-shortcuts-title">⌨️ Keyboard Shortcuts</div>
				<div class="bee-shortcut-item">
					<span>New Chat</span>
					<span class="bee-shortcut-key">Alt+N</span>
				</div>
				<div class="bee-shortcut-item">
					<span>Clear Chat</span>
					<span class="bee-shortcut-key">Ctrl+K</span>
				</div>
				<div class="bee-shortcut-item">
					<span>Toggle History</span>
					<span class="bee-shortcut-key">Ctrl+H</span>
				</div>
				<div class="bee-shortcut-item">
					<span>Open Settings</span>
					<span class="bee-shortcut-key">Ctrl+,</span>
				</div>
				<div class="bee-shortcut-item">
					<span>Voice Input</span>
					<span class="bee-shortcut-key">Ctrl+;</span>
				</div>
				<div class="bee-shortcut-item">
					<span>Send Message</span>
					<span class="bee-shortcut-key">Enter</span>
				</div>
				<div class="bee-shortcut-item">
					<span>Close Panel</span>
					<span class="bee-shortcut-key">Esc</span>
				</div>
			</div>
		</div>`);
	}

	_card(action, icon, label, sub) {
		return `<button class="bee-action" data-action="${action}">
			<div class="bee-action-icon">${this._ico(icon)}</div>
			<div>
				<div class="bee-action-label">${label}</div>
				<div class="bee-action-sub">${sub}</div>
			</div>
		</button>`;
	}

	/* ── Events ─────────────────────────────────── */

	_bind() {
		const s = this;

		$(document)
			.on("click", "#bee-fab", () => s._toggle())
			.on("click", "#bee-close", () => s._close())
			.on("click", "#bee-toggle-sb", () => s._toggleSidebar())
			.on("click", "#bee-new-btn", () => s._newChat())
			.on("click", "#bee-new-from-sb", () => s._newChat())
			.on("click", "#bee-clear-btn", () => s._clearChat())
			.on("click", "#bee-maximize-btn", () => s._toggleMaximize())
			.on("click", ".bee-action", function () { s._quickAction($(this).data("action")); })
			.on("click", "#bee-send", () => s._sendMessage())
			.on("click", "#bee-voice-btn", () => s._toggleVoiceInput())
			.on("click", "#bee-settings-btn", () => s._openSettings())
			.on("click", "#bee-settings-close", () => s._closeSettings())
			.on("click", ".bee-theme-option", function () { s._setTheme($(this).data("theme")); })
			.on("click", "#bee-voice-toggle", function () { s._toggleVoicePreference(); })
			.on("click", "#bee-export-txt", () => s._exportAsText())
			.on("click", "#bee-export-pdf", () => s._exportAsPDF())
			.on("click", ".bee-export-excel-meta-btn", function () {
				const id = $(this).closest(".bee-msg-group").find("table").first().attr("id");
				if (id) s._exportTableToCSV(id); 
			})
			.on("click", "#bee-show-shortcuts", () => s._showShortcuts())
			.on("click", "#bee-shortcuts-modal", function (e) {
				if ($(e.target).closest(".bee-shortcuts-content").length === 0) {
					s._hideShortcuts();
				}
			})
			.on("keydown", "#bee-input", (e) => {
				if (e.which === 13 && !e.shiftKey) {
					e.preventDefault();
					s._sendMessage();
				}
			})
			.on("input", "#bee-input", function () {
				this.style.height = "auto";
				this.style.height = Math.min(this.scrollHeight, 96) + "px";
			})
			// Session list
			.on("click", ".bee-session-item", function (e) {
				if ($(e.target).hasClass("bee-session-del") || $(e.target).closest(".bee-session-del").length) return;
				s._loadSession($(this).data("id"));
			})
			.on("click", ".bee-session-del", function (e) {
				e.stopPropagation();
				s._deleteSession($(this).data("id"));
			})
			// Reactions
			.on("click", ".bee-react-btn", function () {
				s._saveReaction($(this).data("id"), $(this).data("type"), $(this));
			})
			.on("click", ".bee-play-btn", function () {
				if (s.tts) {
					const textToPlay = decodeURIComponent($(this).data("text") || "");
					if (textToPlay) {
						const wasEnabled = s.tts.ttsEnabled;
						s.tts.ttsEnabled = true;
						s.tts.synthesizeAndPlay(textToPlay);
						s.tts.ttsEnabled = wasEnabled;
					}
				} else {
					frappe.show_alert({ message: "TTS Module is missing or not initialized.", indicator: "red" });
				}
			})
			// Outside click closes panel
			.on("click.bee", (e) => {
				if (s.isOpen
					&& !$(e.target).closest("#bee-panel").length
					&& !$(e.target).closest("#bee-fab").length) {
					s._close();
				}
			});
	}

	/* ── Keyboard Shortcuts ──────────────────────── */

	_setupKeyboardShortcuts() {
		const s = this;
		$(document).on("keydown", (e) => {
			if (!s.isOpen) return;

			if (e.altKey && e.which === 78) { // Alt+N
				e.preventDefault();
				s._newChat();
			}

			if (e.ctrlKey || e.metaKey) {
				switch (e.which) {
					case 75: // Ctrl+K (Clear Chat)
						e.preventDefault();
						s._clearChat();
						break;
					case 72: // Ctrl+H (Toggle Sidebar)
						e.preventDefault();
						s._toggleSidebar();
						break;
					case 188: // Ctrl+, (Settings)
						e.preventDefault();
						s._openSettings();
						break;
					case 186: // Ctrl+; (Voice Input)
						e.preventDefault();
						s._toggleVoiceInput();
						break;
				}
			}

			// Esc to close
			if (e.which === 27) {
				e.preventDefault();
				s._close();
			}
		});
	}

	/* ── Settings ────────────────────────────────── */

	_openSettings() {
		$("#bee-settings").addClass("is-open");
		this._updateThemeUI();
		this._updateVoiceToggle();
	}

	_closeSettings() {
		$("#bee-settings").removeClass("is-open");
	}

	_toggleVoicePreference() {
		this.voiceEnabled = !this.voiceEnabled;
		this._updateVoiceToggle();
		frappe.call({
			method: "frappe.client.set_value",
			args: {
				doctype: "User",
				name: frappe.session.user,
				fieldname: "bee_ai_voice_enabled",
				value: this.voiceEnabled ? 1 : 0
			},
			async: true
		});
	}

	_updateVoiceToggle() {
		const $toggle = $("#bee-voice-toggle");
		if (this.voiceEnabled) {
			$toggle.addClass("on").removeClass("off");
		} else {
			$toggle.addClass("off").removeClass("on");
		}
	}

	_showShortcuts() {
		$("#bee-shortcuts-modal").addClass("show");
	}

	_hideShortcuts() {
		$("#bee-shortcuts-modal").removeClass("show");
	}

	/* ── Voice Input/Output ──────────────────────── */

	_initVoice() {
		const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
		if (!SpeechRecognition) {
			console.warn("bee AI: Speech Recognition not supported");
			$("#bee-voice-btn").css("opacity", ".5").prop("disabled", true);
			return;
		}
		this.recognition = new SpeechRecognition();
		this.recognition.continuous = false;
		this.recognition.interimResults = true;
		this.recognition.lang = "en-US";

		this.recognition.onstart = () => {
			this.isListening = true;
			$("#bee-voice-btn").css("background", "#ef4444");
		};

		this.recognition.onresult = (event) => {
			let transcript = "";
			for (let i = event.resultIndex; i < event.results.length; i++) {
				transcript += event.results[i][0].transcript;
			}
			if (event.results[event.results.length - 1].isFinal) {
				$("#bee-input").val(transcript).focus();
				this._sendMessage();
			}
		};

		this.recognition.onerror = (event) => {
			console.error("bee AI: Speech recognition error", event.error);
			frappe.show_alert({ message: __("Voice input failed"), indicator: "red" });
		};

		this.recognition.onend = () => {
			this.isListening = false;
			$("#bee-voice-btn").css("background", "");
		};
	}

	_toggleVoiceInput() {
		if (!this.recognition) {
			frappe.show_alert({ message: __("Voice input not supported"), indicator: "orange" });
			return;
		}

		if (this.isListening) {
			this.recognition.stop();
		} else {
			$("#bee-input").val("").focus();
			this.recognition.start();
		}
	}

	/* ── Export Functionality ────────────────────── */

	_exportAsText() {
		if (!this.sessionId && !this.chatHistory.length) {
			frappe.show_alert({ message: __("No chat to export"), indicator: "orange" });
			return;
		}

		const title = this.sessionTitle || "Chat";
		let content = `=== ${title} ===\n\n`;

		this.chatHistory.forEach((msg, idx) => {
			const role = msg.role === "user" ? "You" : "Bee AI";
			content += `[${role}]\n${msg.content}\n\n`;
		});

		const element = document.createElement("a");
		element.setAttribute("href", "data:text/plain;charset=utf-8," + encodeURIComponent(content));
		element.setAttribute("download", `${title.replace(/\s+/g, "_")}_${Date.now()}.txt`);
		element.style.display = "none";
		document.body.appendChild(element);
		element.click();
		document.body.removeChild(element);

		frappe.show_alert({ message: __("Chat exported as TXT"), indicator: "green" });
	}

	_exportAsPDF() {
		if (!this.sessionId && !this.chatHistory.length) {
			frappe.show_alert({ message: __("No chat to export"), indicator: "orange" });
			return;
		}

		// Check if html2pdf is available
		if (typeof html2pdf === "undefined") {
			frappe.show_alert({ message: __("PDF library loading..."), indicator: "blue" });

			// Dynamically load html2pdf
			const script = document.createElement("script");
			script.src = "https://cdnjs.cloudflare.com/ajax/libs/html2pdf.js/0.10.1/html2pdf.bundle.min.js";
			script.onload = () => {
				this._generatePDF();
			};
			document.head.appendChild(script);
		} else {
			this._generatePDF();
		}
	}

	_generatePDF() {
		const title = this.sessionTitle || "Chat";
		let html = `
			<div style="font-family: Arial, sans-serif; padding: 20px;">
				<h1>${frappe.utils.escape_html(title)}</h1>
				<p style="color: #666; font-size: 12px;">Exported on ${new Date().toLocaleString()}</p>
				<hr style="border: none; border-top: 1px solid #ddd; margin: 20px 0;">
		`;

		this.chatHistory.forEach((msg) => {
			const isUser = msg.role === "user";
			const bgColor = isUser ? "#f0e7ff" : "#f5f5f5";
			const role = isUser ? "You" : "Bee AI";

			html += `
				<div style="background: ${bgColor}; padding: 12px; margin: 10px 0; border-radius: 8px;">
					<strong style="color: #7c3aed;">${role}</strong>
					<p style="margin: 8px 0 0 0; color: #333;">${frappe.utils.escape_html(msg.content).replace(/\n/g, "<br>")}</p>
				</div>
			`;
		});

		html += `</div>`;

		const element = document.createElement("div");
		element.innerHTML = html;

		const opt = {
			margin: 10,
			filename: `${title.replace(/\s+/g, "_")}_${Date.now()}.pdf`,
			image: { type: "jpeg", quality: 0.98 },
			html2canvas: { scale: 2 },
			jsPDF: { orientation: "portrait", unit: "mm", format: "a4" }
		};

		html2pdf().set(opt).from(element).save();
		frappe.show_alert({ message: __("Chat exported as PDF"), indicator: "green" });
	}

	_exportTableToCSV(tableId) {
		const table = document.getElementById(tableId);
		if (!table) return;

		let csvContent = "";
		const rows = table.querySelectorAll("tr");

		for (let i = 0; i < rows.length; i++) {
			const row = [], cols = rows[i].querySelectorAll("td, th");

			for (let j = 0; j < cols.length; j++) {
				let data = cols[j].innerText.replace(/(\\r\\n|\\n|\\r)/gm, "").trim();
				// Escape double quotes
				data = data.replace(/"/g, '""');
				// Put in quotes
				row.push('"' + data + '"');
			}
			csvContent += row.join(",") + "\n";
		}

		const blob = new Blob(["\uFEFF" + csvContent], { type: 'text/csv;charset=utf-8;' }); // adding BOM
		const link = document.createElement("a");
		const url = URL.createObjectURL(blob);

		link.setAttribute("href", url);
		link.setAttribute("download", `bee_ai_table_${Date.now()}.csv`);
		link.style.display = 'none';

		document.body.appendChild(link);
		link.click();
		document.body.removeChild(link);
		frappe.show_alert({ message: __("Table exported as CSV"), indicator: "green" });
	}

	/* ── Open / Close ───────────────────────────── */

	_toggle() { this.isOpen ? this._close() : this._open(); }

	_open() {
		this.isOpen = true;
		$("#bee-panel").addClass("is-open");
		$("#bee-fab").addClass("is-open");
		setTimeout(() => $("#bee-input").focus(), 300);
	}

	_close() {
		this.isOpen = false;
		$("#bee-panel").removeClass("is-open");
		$("#bee-fab").removeClass("is-open");
		this._closeSettings();
	}

	_toggleMaximize() {
		$("#bee-panel, #bee-settings").toggleClass("bee-half-screen");
	}

	_toggleSidebar() {
		this.sidebarOpen = !this.sidebarOpen;
		$("#bee-sidebar").toggleClass("visible", this.sidebarOpen);
	}

	/* ── Sessions (Conversations) ──────────────── */

	_loadSessions() {
		frappe.call({
			method: "frappe.client.get_list",
			args: {
				doctype: "Bee Chat Session",
				filters: { owner: frappe.session.user },
				fields: ["name", "title", "modified"],
				order_by: "modified desc",
				limit_page_length: 30,
			},
			callback: (r) => {
				this.sessionList = r.message || [];
				this._renderSessionList();
			},
			error: (err) => {
				console.warn("bee AI: Could not load sessions", err);
				this.sessionList = [];
				this._renderSessionList();
			}
		});
	}

	_renderSessionList() {
		const $list = $("#bee-session-list").empty();
		if (!this.sessionList.length) {
			$list.html(`<div style="padding:14px 10px;color:var(--bee-text-tertiary);font-size:11px;text-align:center">No history yet</div>`);
			return;
		}
		this.sessionList.forEach(sess => {
			const active = sess.name === this.sessionId ? " active" : "";
			$list.append(`
				<div class="bee-session-item${active}" data-id="${sess.name}">
					${this._ico("chat")}
					<div class="bee-session-name">${frappe.utils.escape_html(sess.title || "Chat")}</div>
					<button class="bee-session-del" data-id="${sess.name}" title="Delete">×</button>
				</div>`);
		});
	}

	_newChat() {
		this._showWelcome();
		this.sessionId = null;
		this.sessionTitle = "New Chat";
		this.chatHistory = [];
		$("#bee-session-label").text("New Chat");
		$(".bee-session-item").removeClass("active");
		if (window.innerWidth < 480) {
			this.sidebarOpen = false;
			$("#bee-sidebar").removeClass("visible");
		}
	}

	_loadSession(sessionId) {
		this.sessionId = sessionId;
		const $chat = $("#bee-chat");
		$chat.addClass("active").html(`<div class="bee-loading-msg"><div class="bee-spinner"></div></div>`);
		$("#bee-welcome, #bee-actions").hide();

		$(".bee-session-item").removeClass("active");
		$(`.bee-session-item[data-id="${sessionId}"]`).addClass("active");

		// Load messages
		frappe.call({
			method: "frappe.client.get_list",
			args: {
				doctype: "Bee Chat Message",
				filters: { session: sessionId },
				fields: ["name", "role", "content", "creation", "user_reaction"],
				order_by: "creation asc",
				limit_page_length: 60,
			},
			callback: (r) => {
				if (!r.message) {
					$chat.html(`<div style="text-align:center;color:var(--bee-text-tertiary);padding:20px">No messages yet</div>`);
					return;
				}

				const messages = r.message;
				this.chatHistory = [];

				// Get session title
				frappe.call({
					method: "frappe.client.get",
					args: { doctype: "Bee Chat Session", name: sessionId },
					callback: (sr) => {
						if (sr.message) {
							this.sessionTitle = sr.message.title || "Chat";
							$("#bee-session-label").text(this.sessionTitle);
						}
					}
				});

				$chat.html("");

				if (!messages.length) {
					$chat.html(`<div style="text-align:center;color:var(--bee-text-tertiary);font-size:12px;padding:20px">No messages yet</div>`);
					return;
				}

				let lastDate = null;
				messages.forEach(m => {
					const d = frappe.datetime.str_to_user(m.creation, true);
					if (d !== lastDate) {
						$chat.append(`<div class="bee-date-div"><span>${d}</span></div>`);
						lastDate = d;
					}

					this.chatHistory.push({
						role: m.role === "user" ? "user" : "assistant",
						content: m.content
					});

					this._addBubble(
						m.content,
						m.role === "user" ? "user" : "bot",
						m.name,
						m.user_reaction
					);
				});
				this._scrollBottom();
			},
			error: (err) => {
				console.error("bee AI: Error loading messages", err);
				$chat.html(`<div style="text-align:center;color:red;padding:20px">Failed to load messages</div>`);
			}
		});

		if (window.innerWidth < 480) {
			this.sidebarOpen = false;
			$("#bee-sidebar").removeClass("visible");
		}
	}

	_deleteSession(sessionId) {
		frappe.confirm(__("Delete this conversation?"), () => {
			frappe.call({
				method: "frappe.client.delete",
				args: { doctype: "Bee Chat Session", name: sessionId },
				callback: () => {
					if (this.sessionId === sessionId) this._newChat();
					this.sessionList = this.sessionList.filter(s => s.name !== sessionId);
					this._renderSessionList();
					frappe.show_alert({ message: __("Conversation deleted"), indicator: "green" });
				},
				error: (err) => {
					console.error("bee AI: Error deleting session", err);
					frappe.show_alert({ message: __("Error deleting conversation"), indicator: "red" });
				}
			});
		});
	}

	_clearChat() {
		if (!this.sessionId) return;
		frappe.confirm(__("Clear all messages in this chat?"), () => {
			frappe.call({
				method: "frappe.client.get_list",
				args: {
					doctype: "Bee Chat Message",
					filters: { session: this.sessionId },
					fields: ["name"],
					limit_page_length: 0,
				},
				callback: (r) => {
					if (r.message && r.message.length) {
						r.message.forEach(msg => {
							frappe.call({
								method: "frappe.client.delete",
								args: { doctype: "Bee Chat Message", name: msg.name },
								async: true,
							});
						});
						$("#bee-chat").html("");
						this.chatHistory = [];
						frappe.show_alert({ message: __("Chat cleared"), indicator: "green" });
					}
				}
			});
		});
	}

	/* ── Quick actions ──────────────────────────── */

	_quickAction(action) {
		const prompts = {
			analyze: "📊 Give me a summary of pending invoices and key business metrics.",
			create: "📝 I want to create a new Sales Invoice. What are the steps?",
			search: "🔍 How do I search for a specific record in ERPNext?",
			learn: "📚 Explain the most common ERPNext workflows I should know.",
		};
		this._showChat();
		this._doSend(prompts[action] || action);
	}

	/* ── Chat ───────────────────────────────────── */

	_sendMessage() {
		const $inp = $("#bee-input");
		const text = $inp.val().trim();
		if (!text || this.busy) return;
		$inp.val("").css("height", "auto");
		this._showChat();
		this._doSend(text);
	}

	_doSend(text) {
		this.busy = true;
		$("#bee-send").prop("disabled", true);

		this._addBubble(text, "user");
		const $typing = this._addTyping();
		this._scrollBottom();

		frappe.call({
			method: "bee_ai.api.bee_get_context",
			args: { question: text },
			callback: (contextResp) => {
				const erpContext = contextResp.message || "No ERP data found.";
				const systemPrompt = this._buildSystemPrompt(erpContext);

				this._callAiApi(text, systemPrompt, (aiReply, hasError) => {
					$typing.remove();
					this.busy = false;
					$("#bee-send").prop("disabled", false);

					this._ensureSession(() => {
						if (this.sessionTitle === "New Chat") {
							let cleanTitle = text
								.replace(/[^a-zA-Z0-9 ]/g, "")
								.trim()
								.substring(0, 40);
							this.sessionTitle = cleanTitle || "Chat";

							frappe.call({
								method: "frappe.client.set_value",
								args: {
									doctype: "Bee Chat Session",
									name: this.sessionId,
									fieldname: "title",
									value: this.sessionTitle
								},
								callback: () => {
									this._loadSessions();
								}
							});
							$("#bee-session-label").text(this.sessionTitle);
						}

						this._saveMessage("user", text);
						this._saveMessage("assistant", aiReply, (msgName) => {
							if (!hasError && msgName && typeof $botBubble !== 'undefined') {
								const $meta = $botBubble.find(".bee-meta");
								let exportBtn = '';
								if (aiReply.includes("|") && aiReply.includes("---")) {
									exportBtn = `<button class="bee-export-excel-meta-btn" title="Download Excel" style="background:transparent; border:none; cursor:pointer;" data-id="${msgName}">⬇️</button>`;
								}
								$meta.append(`
			${exportBtn}
			<button class="bee-react-btn" data-type="thumbsup" data-id="${msgName}" title="Good response">👍</button>
			<button class="bee-react-btn" data-type="thumbsdown" data-id="${msgName}" title="Bad response">👎</button>`);
							}
						});
					});

					const $botBubble = this._addBubble(aiReply, hasError ? "bot error" : "bot");
					this._scrollBottom();

					this.chatHistory.push({ role: "user", content: text });
					this.chatHistory.push({ role: "assistant", content: aiReply });

					// Auto-play TTS for bot responses
					if (!hasError && this.tts && this.tts.ttsEnabled) {
						setTimeout(() => {
							this.tts.synthesizeAndPlay(aiReply);
						}, 500);
					}
				});
			},
			error: (err) => {
				$typing.remove();
				this.busy = false;
				$("#bee-send").prop("disabled", false);
				console.error("bee AI: Context fetch error", err);
				this._addBubble("❌ Failed to fetch ERP context. Please try again.", "bot error");
				this._scrollBottom();
			}
		});
	}

	_ensureSession(callback) {
		if (this.sessionId) {
			callback();
			return;
		}

		frappe.call({
			method: "frappe.client.insert",
			args: {
				doc: {
					doctype: "Bee Chat Session",
					title: this.sessionTitle || "New Chat",
				}
			},
			callback: (r) => {
				if (r.message) {
					this.sessionId = r.message.name;
					this.sessionTitle = r.message.title;
					$("#bee-session-label").text(this.sessionTitle);
					this._loadSessions();
					callback();
				}
			},
			error: (err) => {
				console.error("bee AI: Error creating session", err);
				frappe.show_alert({ message: __("Error creating session"), indicator: "red" });
			}
		});
	}

	_saveMessage(role, content, callback) {
		if (!this.sessionId) return;

		frappe.call({
			method: "frappe.client.insert",
			args: {
				doc: {
					doctype: "Bee Chat Message",
					session: this.sessionId,
					role: role === "user" ? "user" : "assistant",
					content: content,
				}
			},
			async: true,
			callback: (r) => {
				if (r.message && callback) callback(r.message.name);
			},
			error: (err) => {
				console.error("bee AI: Error saving message", err);
			}
		});
	}

	_buildSystemPrompt(erpContext) {
		const company = frappe.defaults.get_global_default("company") || "your company";
		return `You are bee AI — a smart, friendly, and HUMAN-LIKE ERP assistant for ${company}.
Your goal is to answer questions using business data while being helpful and conversational (like ChatGPT).

TONE & BEHAVIOR:
- Respond in the same language as the user (English, Hindi, Hinglish, etc.)
- If asked for a summary, give a high-level overview.

CRITICAL RULES:
1. NO HALLUCINATION: If the provided ERP context does not contain the answer, gracefully say you don't have that information.
2. LIST FORMATTING: Use clean Markdown bullet points for simple lists.
3. TABLE FORMATTING: If providing a list of records or data, MUST use Markdown Tables.
4. DETAILED FIELDS: Provide exact values from the context. Only summarize if extremely long.
5. NO TECHNOLOGY TALK: Never mention JSON, field names, or internal IDs.
6. CURRENCY: Use ₹ for Indian amounts, $ for others based on context.

ERP DATA CONTEXT:
${erpContext}

Answer naturally and briefly based on the provided ERP data.`;
	}

	_callAiApi(userQuestion, systemPrompt, callback) {
		const chatHistory = this.chatHistory.map(m => ({
			role: m.role === "user" ? "user" : "assistant",
			content: m.content
		}));

		frappe.call({
			method: "bee_ai.api.call_ai_model",
			args: {
				user_message: userQuestion,
				system_prompt: systemPrompt,
				chat_history: JSON.stringify(chatHistory)
			},
			callback: (r) => {
				if (r.message) {
					if (r.message.success) {
						callback(r.message.message, false);
					} else {
						callback(r.message.error || "❌ Error calling AI model", true);
					}
				} else {
					callback("❌ No response from server", true);
				}
			},
			error: (err) => {
				console.error("bee AI: Backend call error", err);
				callback("⚠️ Error communicating with server", true);
			}
		});
	}

	_addBubble(text, type, msgId, existingReaction) {
		const $chat = $("#bee-chat");
		const isUser = type === "user";
		const isErr = type.includes("error");
		const cls = isUser ? "user" : ("bot" + (isErr ? " error" : ""));
		const time = new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
		const html = this._formatText(frappe.utils.escape_html(text));

		let playBtn = '';
		if (!isUser && !isErr) {
			playBtn = `<button class="bee-play-btn" title="Read aloud" data-text="${encodeURIComponent(text)}">🔊</button>`;
		}

		let exportBtn = '';
		if (html.includes('<table')) {
			exportBtn = `<button class="bee-export-excel-meta-btn" title="Download Excel" style="background:transparent; border:none; cursor:pointer;" data-id="${msgId}">⬇️</button>`;
		}

		const reactions = (!isUser && msgId) ? `
			${exportBtn}
			<button class="bee-react-btn${existingReaction === "thumbsup" ? " active thumbsup" : ""}"
			        data-type="thumbsup"   data-id="${msgId}" title="Good response">👍</button>
			<button class="bee-react-btn${existingReaction === "thumbsdown" ? " active thumbsdown" : ""}"
			        data-type="thumbsdown" data-id="${msgId}" title="Bad response">👎</button>` : "";

		const $el = $(`
			<div class="bee-msg-group ${isUser ? "user" : "bot"}">
				<div class="bee-bubble ${cls}">${html}</div>
				<div class="bee-meta"><span>${time}</span>${playBtn}${reactions}</div>
			</div>`);
		$chat.append($el);
		return $el;
	}

	_addTyping() {
		const $chat = $("#bee-chat");
		const $el = $(`<div class="bee-msg-group bot">
			<div class="bee-typing"><span></span><span></span><span></span></div>
		</div>`);
		$chat.append($el);
		return $el;
	}

	_saveReaction(msgId, reaction, $btn) {
		frappe.call({
			method: "frappe.client.set_value",
			args: {
				doctype: "Bee Chat Message",
				name: msgId,
				fieldname: "user_reaction",
				value: reaction,
			},
			callback: () => {
				$btn.closest(".bee-meta").find(".bee-react-btn").removeClass("active thumbsup thumbsdown");
				$btn.addClass("active " + reaction);
				frappe.show_alert({ message: __("Feedback saved. Thanks!"), indicator: "green" });
			},
			error: (err) => {
				console.error("bee AI: Error saving reaction", err);
				frappe.show_alert({ message: __("Error saving feedback"), indicator: "red" });
			}
		});
	}

	/* ── UI helpers ─────────────────────────────── */

	_showChat() {
		$("#bee-welcome, #bee-actions").hide();
		$("#bee-chat").addClass("active");
	}

	_showWelcome() {
		$("#bee-chat").removeClass("active").html("");
		$("#bee-welcome, #bee-actions").show();
	}

	_scrollBottom() {
		const $c = $("#bee-chat");
		$c.scrollTop($c[0]?.scrollHeight || 0);
	}

	_greeting() {
		const h = new Date().getHours();
		return h < 12 ? "morning" : h < 17 ? "afternoon" : "evening";
	}

	_formatText(html) {
		// Basic markdown
		html = html.replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>");
		html = html.replace(/`([^`]+)`/g, "<code style='background:rgba(255,255,255,.12);padding:1px 5px;border-radius:4px;font-size:11px'>$1</code>");

		// Table to HTML logic
		if (html.includes("|")) {
			html = this._parseMarkdownTables(html);
		}

		html = html.replace(/\n/g, "<br>");
		return html;
	}

	_parseMarkdownTables(text) {
		const lines = text.replace(/\\n/g, '\n').split('\n');
		let inTable = false;
		let tableHtml = '';
		let finalHtml = '';

		for (let i = 0; i < lines.length; i++) {
			let line = lines[i].trim();

			if (line.startsWith('|') && line.endsWith('|')) {
				if (!inTable) {
					inTable = true;
					this.tableIdCount++;
					tableHtml = `<div class="bee-table-responsive" style="margin-top:10px; margin-bottom:10px; border-radius: 8px; overflow: hidden; border: 1px solid rgba(255,255,255,0.1);">
						<table id="bee-table-${this.tableIdCount}" style="width: 100%; border-collapse: collapse; font-size: 13px;">`;
				}

				// Handle separator line
				if (line.replace(/[\s|:-]/g, "") === "") {
					continue;
				}

				let cells = line.split('|').slice(1, -1);
				
				// Fix: skip empty hallucinated rows
				if (cells.every(c => c.trim() === "")) {
					continue;
				}

				let isHeader = (tableHtml.match(/<tr/g) || []).length === 0;
				let cellTag = isHeader ? 'th' : 'td';
				let cellStyle = isHeader ? 'background: rgba(255,255,255,0.1); font-weight: 600; padding: 8px; text-align: left;' : 'padding: 8px; border-top: 1px solid rgba(255,255,255,0.05);';

				tableHtml += '<tr>';
				cells.forEach(cell => {
					tableHtml += `<${cellTag} style="${cellStyle}">${cell.trim()}</${cellTag}>`;
				});
				tableHtml += '</tr>';
			} else {
				if (inTable) {
					inTable = false;
					tableHtml += `</table></div>`;
					finalHtml += tableHtml;
					tableHtml = '';
				}
				finalHtml += line + '\n';
			}
		}

		if (inTable) {
			tableHtml += `</table></div>`;
			finalHtml += tableHtml;
		}

		return finalHtml.trim();
	}

	/* ── SVG icons ──────────────────────────────── */

	_ico(n) {
		const i = {
			star: `<svg viewBox="0 0 24 24"><path d="M12 2l3.09 6.26L22 9.27l-5 4.87 1.18 6.88L12 17.77l-6.18 3.25L7 14.14 2 9.27l6.91-1.01z"/></svg>`,
			history: `<svg viewBox="0 0 24 24"><path d="M13 3a9 9 0 0 0-9 9H1l3.89 3.89.07.14L9 12H6c0-3.87 3.13-7 7-7s7 3.13 7 7-3.13 7-7 7a6.97 6.97 0 0 1-4.93-2.06l-1.42 1.42A8.9 8.9 0 0 0 13 21a9 9 0 0 0 0-18zm-1 5v5l4.28 2.54.72-1.21-3.5-2.08V8H12z"/></svg>`,
			close: `<svg viewBox="0 0 24 24"><path d="M19 6.41L17.59 5 12 10.59 6.41 5 5 6.41 10.59 12 5 17.59 6.41 19 12 13.41 17.59 19 19 17.59 13.41 12z"/></svg>`,
			trash: `<svg viewBox="0 0 24 24"><path d="M6 19c0 1.1.9 2 2 2h8c1.1 0 2-.9 2-2V7H6v12zM19 4h-3.5l-1-1h-5l-1 1H5v2h14V4z"/></svg>`,
			edit: `<svg viewBox="0 0 24 24"><path d="M3 17.25V21h3.75L17.81 9.94l-3.75-3.75L3 17.25zM20.71 7.04a1 1 0 0 0 0-1.41l-2.34-2.34a1 1 0 0 0-1.41 0l-1.83 1.83 3.75 3.75 1.83-1.83z"/></svg>`,
			bar: `<svg viewBox="0 0 24 24"><path d="M5 9.2h3V19H5V9.2zM10.6 5h2.8v14h-2.8V5zM16.2 13h2.8v6h-2.8v-6z"/></svg>`,
			doc: `<svg viewBox="0 0 24 24"><path d="M14 2H6c-1.1 0-2 .9-2 2v16c0 1.1.9 2 2 2h12c1.1 0 2-.9 2-2V8l-6-6zm2 16H8v-2h8v2zm0-4H8v-2h8v2zm-3-5V3.5L18.5 9H13z"/></svg>`,
			search: `<svg viewBox="0 0 24 24"><path d="M15.5 14h-.79l-.28-.27C15.41 12.59 16 11.11 16 9.5 16 5.91 13.09 3 9.5 3S3 5.91 3 9.5 5.91 16 9.5 16c1.61 0 3.09-.59 4.23-1.57l.27.28v.79l5 4.99L20.49 19l-4.99-5zm-6 0C7.01 14 5 11.99 5 9.5S7.01 5 9.5 5 14 7.01 14 9.5 11.99 14 9.5 14z"/></svg>`,
			help: `<svg viewBox="0 0 24 24"><path d="M12 2C6.48 2 2 6.48 2 12s4.48 10 10 10 10-4.48 10-10S17.52 2 12 2zm1 17h-2v-2h2v2zm2.07-7.75l-.9.92C13.45 12.9 13 13.5 13 15h-2v-.5c0-1.1.45-2.1 1.17-2.83l1.24-1.26c.37-.36.59-.86.59-1.41 0-1.1-.9-2-2-2s-2 .9-2 2H8c0-2.21 1.79-4 4-4s4 1.79 4 4c0 .88-.36 1.68-.93 2.25z"/></svg>`,
			send: `<svg viewBox="0 0 24 24"><path d="M2.01 21L23 12 2.01 3 2 10l15 2-15 2z"/></svg>`,
			chat: `<svg viewBox="0 0 24 24"><path d="M20 2H4c-1.1 0-2 .9-2 2v18l4-4h14c1.1 0 2-.9 2-2V4c0-1.1-.9-2-2-2z"/></svg>`,
			settings: `<svg viewBox="0 0 24 24"><path d="M19.14 12.94c.04-.3.06-.61.06-.94 0-.32-.02-.64-.07-.94l1.72-1.35c.15-.12.19-.34.1-.51l-1.63-2.82c-.1-.17-.3-.25-.48-.15l-2.03 1.6c-.42-.32-.9-.6-1.42-.82l-.31-2.55c-.04-.24-.24-.41-.48-.41h-3.26c-.24 0-.43.17-.47.41l-.31 2.55c-.52.22-1 .5-1.42.82l-2.03-1.6c-.18-.1-.38-.02-.48.15l-1.63 2.82c-.1.17-.06.39.1.51l1.72 1.35c-.05.3-.07.62-.07.94s.02.64.07.94l-1.72 1.35c-.15.12-.19.34-.1.51l1.63 2.82c.1.17.3.25.48.15l2.03-1.6c.42.32.9.6 1.42.82l.31 2.55c.05.24.24.41.48.41h3.26c.24 0 .44-.17.47-.41l.31-2.55c.52-.22 1-.5 1.42-.82l2.03 1.6c.18.1.38.02.48-.15l1.63-2.82c.1-.17.06-.39-.1-.51l-1.72-1.35zM12 15.6c-1.98 0-3.6-1.62-3.6-3.6s1.62-3.6 3.6-3.6 3.6 1.62 3.6 3.6-1.62 3.6-3.6 3.6z"/></svg>`,
			mic: `<svg viewBox="0 0 24 24"><path d="M12 14c1.66 0 3-1.34 3-3V5c0-1.66-1.34-3-3-3S9 3.34 9 5v6c0 1.66 1.34 3 3 3zm5.3-3c0 3-2.54 5.1-5.3 5.1S6.7 14 6.7 11H5c0 3.41 2.72 6.23 6 6.72V21h2v-3.28c3.28-.48 6-3.3 6-6.72h-1.7z"/></svg>`,
			maximize: `<svg viewBox="0 0 24 24"><path d="M3 3h8v2H5v6H3V3zm18 0h-8v2h6v6h2V3zM3 21h8v-2H5v-6H3v8zm18 0h-8v-2h6v-6h2v8z"/></svg>`,
		};
		return i[n] || "";
	}
};

/* ── Bootstrap ──────────────────────────────────────────────────── */

$(document).ready(function () {
	frappe.after_ajax(function () {
		if (frappe.session && frappe.session.user !== "Guest") {
			if (!bee_ai._instance) {
				bee_ai._instance = new bee_ai.Widget();
			}
		}
	});
});

$(document).on("page-change", function () {
	if (!frappe.session || frappe.session.user === "Guest") return;
	if (bee_ai._instance) {
		if (!$("#bee-fab").length) {
			bee_ai._instance._render();
			bee_ai._instance._bind();
		}
	} else {
		bee_ai._instance = new bee_ai.Widget();
	}
});