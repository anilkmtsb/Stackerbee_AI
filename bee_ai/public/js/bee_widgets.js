frappe.provide("bee_ai");

bee_ai.Widget = class {
    constructor() {
        // Prevent duplicate initialization
        if ($("#bee-fab").length || window.bee_ai_instance) {
            return window.bee_ai_instance;
        }

        this.isOpen = false;
        this.busy = false;

        this._init();

        // Store singleton instance
        window.bee_ai_instance = this;
    }

    _init() {
        this._injectCSS();
        this._render();
        this._bind();

        console.log("✅ Bee AI Loaded");
    }

    _injectCSS() {
        if ($("#bee-style-v7").length) return;

        $("head").append(`
            <style id="bee-style-v7">

                #bee-fab {
                    position: fixed;
                    bottom: 20px;
                    right: 20px;
                    z-index: 2147483647;
                    width: 60px;
                    height: 60px;
                    border-radius: 50%;
                    background: #6d28d9;
                    border: none;
                    cursor: pointer;
                    display: flex;
                    align-items: center;
                    justify-content: center;
                    box-shadow: 0 4px 20px rgba(0,0,0,0.3);
                }

                #bee-panel {
                    position: fixed;
                    bottom: 90px;
                    right: 20px;
                    width: 400px;
                    height: 580px;
                    background: white;
                    z-index: 2147483647;
                    border-radius: 16px;
                    display: none;
                    flex-direction: column;
                    overflow: hidden;
                    border: 1px solid #e5e7eb;
                    box-shadow: 0 10px 40px rgba(0,0,0,0.2);
                }

                .bee-header {
                    padding: 15px;
                    background: #111827;
                    color: white;
                    display: flex;
                    align-items: center;
                    justify-content: space-between;
                }

                .bee-chat-area {
                    flex: 1;
                    overflow-y: auto;
                    padding: 15px;
                    background: #f9fafb;
                    display: flex;
                    flex-direction: column;
                    gap: 12px;
                }

                .bee-msg {
                    padding: 10px 14px;
                    border-radius: 12px;
                    max-width: 85%;
                    font-size: 14px;
                    line-height: 1.5;
                    word-break: break-word;
                }

                .bee-msg.user {
                    background: #6d28d9;
                    color: white;
                    align-self: flex-end;
                    border-bottom-right-radius: 4px;
                }

                .bee-msg.bot {
                    background: white;
                    color: #1f2937;
                    align-self: flex-start;
                    border: 1px solid #e5e7eb;
                    border-bottom-left-radius: 4px;
                }

                .bee-input-area {
                    padding: 12px;
                    border-top: 1px solid #e5e7eb;
                    display: flex;
                    gap: 10px;
                    background: white;
                }

                #bee-input {
                    flex: 1;
                    padding: 10px;
                    border-radius: 8px;
                    border: 1px solid #d1d5db;
                    outline: none;
                    font-size: 14px;
                }

                #bee-send-btn {
                    background: #6d28d9;
                    color: white;
                    border: none;
                    padding: 10px 16px;
                    border-radius: 8px;
                    cursor: pointer;
                }

                #bee-send-btn:disabled {
                    opacity: 0.6;
                    cursor: not-allowed;
                }

                @media (max-width: 480px) {
                    #bee-panel {
                        width: calc(100vw - 20px);
                        height: 80vh;
                        right: 10px;
                        bottom: 80px;
                    }
                }

            </style>
        `);
    }

    _render() {
        if ($("#bee-panel").length) return;

        $("body").append(`
            <button id="bee-fab">
                <img 
                    src="https://tzu-uat.m.frappe.cloud/files/logo%20mark.png" 
                    style="width:30px;height:30px;"
                >
            </button>

            <div id="bee-panel">

                <div class="bee-header">
                    <b>Bee AI Assistant</b>

                    <button 
                        id="bee-close-btn"
                        style="
                            background:none;
                            border:none;
                            color:white;
                            font-size:24px;
                            cursor:pointer;
                        "
                    >
                        &times;
                    </button>
                </div>

                <div class="bee-chat-area" id="bee-chat">
                    <div class="bee-msg bot">
                        Connected! I can analyze your ERP data now.
                    </div>
                </div>

                <div class="bee-input-area">
                    <input 
                        type="text"
                        id="bee-input"
                        placeholder="Ask me anything..."
                        autocomplete="off"
                    >

                    <button id="bee-send-btn">
                        Send
                    </button>
                </div>

            </div>
        `);
    }

    _bind() {
        // Remove old handlers first
        $(document).off(".bee_ai");

        // Toggle panel
        $(document).on("click.bee_ai", "#bee-fab", () => {
            this._toggle();
        });

        // Close panel
        $(document).on("click.bee_ai", "#bee-close-btn", () => {
            this._close();
        });

        // Send message
        $(document).on("click.bee_ai", "#bee-send-btn", () => {
            this._sendMessage();
        });

        // Enter key
        $(document).on("keydown.bee_ai", "#bee-input", (e) => {
            if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault();
                this._sendMessage();
            }
        });
    }

    _toggle() {
        this.isOpen ? this._close() : this._open();
    }

    _open() {
        $("#bee-panel").css("display", "flex");
        this.isOpen = true;

        setTimeout(() => {
            $("#bee-input").focus();
        }, 100);
    }

    _close() {
        $("#bee-panel").hide();
        this.isOpen = false;
    }

    _appendMessage(type, text) {
        const safeText = $("<div>").text(text).html();

        $("#bee-chat").append(`
            <div class="bee-msg ${type}">
                ${safeText}
            </div>
        `);

        this._scrollBottom();
    }

    _setLoading(state) {
        this.busy = state;

        $("#bee-send-btn").prop("disabled", state);

        if (state) {
            $("#bee-send-btn").text("...");
        } else {
            $("#bee-send-btn").text("Send");
        }
    }

    _sendMessage() {
        const text = $("#bee-input").val().trim();

        if (!text || this.busy) return;

        this._appendMessage("user", text);

        $("#bee-input").val("");

        this._setLoading(true);

        frappe.call({
            method: "bee_ai.api.bee_chat_engineer",
            args: {
                question: text
            }
        })
        .then((r) => {

            const response =
                r.message?.answer ||
                "No response received.";

            this._appendMessage("bot", response);
        })
        .catch((err) => {

            console.error(err);

            this._appendMessage(
                "bot",
                "Something went wrong. Please try again."
            );
        })
        .finally(() => {
            this._setLoading(false);
        });
    }

    _scrollBottom() {
        const container = $("#bee-chat")[0];

        if (container) {
            container.scrollTop = container.scrollHeight;
        }
    }
};



// Initialize once after Frappe loads
$(document).ready(() => {

    if (frappe.session.user !== "Guest") {

        if (!window.bee_ai_instance) {
            new bee_ai.Widget();
        }
    }
});