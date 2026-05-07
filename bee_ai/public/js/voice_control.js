// ==========================================
// Professional Voice Control Loaded
// ==========================================
console.log("Professional Voice Control Loaded...");
frappe.provide('frappe.ui');

// ==========================================
// Singleton Check (Prevent Duplicates)
// ==========================================
if (!window.voice_control_initialized) {
    window.voice_control_initialized = true;

    // ==========================================
    // Inject Professional CSS
    // Animation + Professional Mic UI
    // ==========================================
    const style = document.createElement('style');
    style.innerHTML = `
        @keyframes mic-pulse {
            0% {
                transform: scale(1);
                text-shadow: 0 0 0px rgba(255, 0, 0, 0);
            }
            50% {
                transform: scale(1.15);
                text-shadow: 0 0 15px rgba(255, 0, 0, 0.6);
            }
            100% {
                transform: scale(1);
                text-shadow: 0 0 0px rgba(255, 0, 0, 0);
            }
        }

        .mic-active {
            color: #ff4d4d !important;
            animation: mic-pulse 1.5s infinite ease-in-out;
        }

        #voice-search-btn i {
            transition: all 0.3s ease;
            font-size: 22px;
            vertical-align: middle;
            color: inherit;
        }

        #voice-control-wrapper {
            padding: 0 8px;
            display: flex;
            align-items: center;
        }
    `;
    document.head.appendChild(style);

    // ==========================================
    // Main Voice Control Class
    // ==========================================
    frappe.ui.VoiceControl = class {
        constructor() {
            this.is_listening = false;
            this.recognition = null;
            this.setup_navbar_button();
        }

        // ==========================================
        // Setup Navbar Microphone Button
        // ==========================================
        setup_navbar_button() {
            if ($('#voice-control-wrapper').length) return;

            const mic_html = `
                <li class="nav-item" id="voice-control-wrapper" style="list-style: none;">
                    <a class="nav-link" id="voice-search-btn" title="Voice Command" style="cursor: pointer; display: flex; align-items: center;">
                        <i class="fa fa-microphone" id="mic-icon"></i>
                    </a>
                </li>
            `;

            const notification_item = $('.notifications-icon').closest('.nav-item');

            if (notification_item.length) {
                $(notification_item[0]).before(mic_html);
            } else {
                const navbar_right = $('.navbar-right, .navbar-nav.ml-auto').first();
                if (navbar_right.length) {
                    navbar_right.prepend(mic_html);
                }
            }

            $(document)
                .off('click', '#voice-search-btn')
                .on('click', '#voice-search-btn', (e) => {
                    e.preventDefault();
                    this.toggle_listening();
                });
        }

        // ==========================================
        // Toggle Listening
        // ==========================================
        toggle_listening() {
            if (this.is_listening) {
                this.stop_recognition();
            } else {
                this.start_recognition();
            }
        }

        // ==========================================
        // Start Voice Recognition
        // ==========================================
        start_recognition() {
            const SpeechRecognition =
                window.SpeechRecognition || window.webkitSpeechRecognition;

            if (!SpeechRecognition) {
                frappe.msgprint({
                    title: __('Browser Support'),
                    indicator: 'red',
                    message: __('Voice Recognition is not supported. Please use <b>Google Chrome</b>.')
                });
                return;
            }

            this.recognition = new SpeechRecognition();

            this.recognition.lang = 'en-US';
            this.recognition.continuous = false;
            this.recognition.interimResults = false;

            this.recognition.onstart = () => {
                this.is_listening = true;
                $('#mic-icon').addClass('mic-active');

                frappe.show_alert({
                    message: __("Listening..."),
                    indicator: 'blue'
                });
            };

            this.recognition.onresult = (event) => {
                const last = event.results.length - 1;

                const command = event.results[last][0].transcript
                    .trim()
                    .toLowerCase();

                this.process_command(command);
                this.stop_recognition();
            };

            this.recognition.onerror = () => this.stop_recognition();

            this.recognition.onend = () => {
                this.stop_recognition();
            };

            this.recognition.start();
        }

        // ==========================================
        // Stop Recognition
        // ==========================================
        stop_recognition() {
            if (!this.is_listening) return;

            this.is_listening = false;

            if (this.recognition) {
                this.recognition.stop();
            }

            $('#mic-icon').removeClass('mic-active');

            frappe.show_alert({
                message: __("Voice Control Off"),
                indicator: 'orange'
            });
        }

        // ==========================================
        // Process Voice Command
        // ==========================================
        process_command(cmd) {
            let clean_cmd = cmd
                .replace(/open |show |go to |list /g, "")
                .trim();

            const shortcuts = {
                "home": "desk",
                "dashboard": "modules",
                "profile": "user-profile",
                "todo": "List/ToDo"
            };

            if (shortcuts[clean_cmd]) {
                frappe.set_route(shortcuts[clean_cmd]);
                return;
            }

            let all_doctypes = [];

            if (
                frappe.boot &&
                frappe.boot.user_info &&
                frappe.boot.user_info.can_read
            ) {
                all_doctypes = frappe.boot.user_info.can_read;
            }

            if (all_doctypes.length > 0) {
                const matched_doctype = all_doctypes.find(
                    d => d.toLowerCase() === clean_cmd
                );

                if (matched_doctype) {
                    frappe.show_alert({
                        message: __("Opening {0}", [matched_doctype]),
                        indicator: 'green'
                    });

                    frappe.set_route("List", matched_doctype);
                    return;
                }
            }

            let title_case_cmd = clean_cmd
                .split(' ')
                .map(w => w.charAt(0).toUpperCase() + w.slice(1))
                .join(' ');

            frappe.show_alert({
                message: __("Navigating to {0}", [title_case_cmd]),
                indicator: 'blue'
            });

            frappe.set_route("List", title_case_cmd);
        }
    };

    // ==========================================
    // Initialize on App Ready
    // ==========================================
    $(document).on('app_ready', () => {
        setTimeout(() => {
            new frappe.ui.VoiceControl();
        }, 1000);
    });
}
