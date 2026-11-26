$(document).ready(function () {
    eel.init()();

    // Load saved conversation memory into chat drawer
    if (eel.getChatHistory) {
        eel.getChatHistory()(function (history) {
            if (Array.isArray(history)) {
                history.forEach(function (item) {
                    if (item.role === "user") {
                        window.zaraAppendChat(item.content, "justify-content-end", "sender_message");
                    } else {
                        window.zaraAppendChat(item.content, "justify-content-start", "receiver_message");
                    }
                });
            }
        });
    }

    $(".text").textillate({
        loop: true,
        sync: true,
        in: {
            effect: "bounceIn",
        },
        out: {
            effect: "bounceOut",
        },
    });

    // Siri configuration
    new SiriWave({
        container: document.getElementById("siri-container"),
        width: 800,
        height: 200,
        style: "ios9",
        amplitude: "1",
        speed: "0.30",
        autostart: true,
    });

    // Siri message animation
    $(".siri-message").textillate({
        loop: true,
        sync: true,
        in: {
            effect: "fadeInUp",
            sync: true,
        },
        out: {
            effect: "fadeOutUp",
            sync: true,
        },
    });

    function triggerVoiceCommand() {
        eel.playAssistantSound();
        $("#Oval").attr("hidden", true);
        $("#SiriWave").attr("hidden", false);
        eel.allCommands()();
    }

    $("#MicBtn").click(function () {
        triggerVoiceCommand();
    });

    $("#StopSpeakBtn").click(function () {
        if (eel.stopSpeaking) {
            eel.stopSpeaking();
        }
    });

    $("#ClearChatBtn").click(function () {
        if (eel.clearChatHistory) {
            eel.clearChatHistory()(function () {
                $("#chat-canvas-body").empty();
                $("#LastResponse").attr("hidden", true).text("");
            });
        }
    });

    // Load settings when Settings Modal opens
    $("#settingsModal").on("show.bs.modal", function () {
        $("#settingsStatus").text("");
        if (eel.getSettings) {
            eel.getSettings()(function (cfg) {
                if (!cfg) return;
                $("#settingProvider").val(cfg.ai_provider || "auto");
                $("#settingModel").val(cfg.ai_model || "");
                $("#settingTtsEngine").val(cfg.tts_engine || "edge");
                $("#settingEdgeVoice").val(cfg.edge_voice || "en-IN-NeerjaNeural");
                $("#settingFaceAuth").prop("checked", cfg.face_auth_enabled !== "false");
                $("#geminiKeyStatus").text(cfg.has_gemini_key ? "(saved)" : "(not set)");
                $("#groqKeyStatus").text(cfg.has_groq_key ? "(saved)" : "(not set)");
                $("#openaiKeyStatus").text(cfg.has_openai_key ? "(saved)" : "(not set)");
            });
        }
    });

    $("#SaveSettingsBtn").click(function () {
        var payload = {
            ai_provider: $("#settingProvider").val(),
            ai_model: $("#settingModel").val(),
            tts_engine: $("#settingTtsEngine").val(),
            edge_voice: $("#settingEdgeVoice").val(),
            face_auth_enabled: $("#settingFaceAuth").is(":checked") ? "true" : "false",
            gemini_api_key: $("#settingGeminiKey").val(),
            groq_api_key: $("#settingGroqKey").val(),
            openai_api_key: $("#settingOpenaiKey").val(),
        };
        eel.saveSettings(payload)(function (ok) {
            if (ok) {
                $("#settingGeminiKey, #settingGroqKey, #settingOpenaiKey").val("");
                $("#settingsStatus").text("Settings saved!").removeClass("text-danger").addClass("text-success");
            }
        });
    });

    $("#AddContactBtn").click(function () {
        var name = $("#quickContactName").val();
        var phone = $("#quickContactPhone").val();
        eel.addQuickContact(name, phone)(function (ok) {
            if (ok) {
                $("#quickContactName, #quickContactPhone").val("");
                $("#settingsStatus").text("Contact added.").removeClass("text-danger").addClass("text-success");
            } else {
                $("#settingsStatus").text("Enter both contact name and phone.").removeClass("text-success").addClass("text-danger");
            }
        });
    });

    $("#AddShortcutBtn").click(function () {
        var kind = $("#quickShortcutKind").val();
        var name = $("#quickShortcutName").val();
        var target = $("#quickShortcutTarget").val();
        eel.addQuickShortcut(kind, name, target)(function (ok) {
            if (ok) {
                $("#quickShortcutName, #quickShortcutTarget").val("");
                $("#settingsStatus").text("Shortcut saved.").removeClass("text-danger").addClass("text-success");
            } else {
                $("#settingsStatus").text("Enter shortcut name and URL/path.").removeClass("text-success").addClass("text-danger");
            }
        });
    });

    document.addEventListener(
        "keyup",
        function (e) {
            if (e.key && e.key.toLowerCase() === "j" && (e.ctrlKey || e.metaKey)) {
                triggerVoiceCommand();
            } else if (e.key === "Escape" && eel.stopSpeaking) {
                eel.stopSpeaking();
            }
        },
        false
    );

    function PlayAssistant(message) {
        if (message && message.trim() !== "") {
            $("#Oval").attr("hidden", true);
            $("#SiriWave").attr("hidden", false);
            eel.allCommands(message.trim());
            $("#chatbox").val("");
            $("#MicBtn").attr("hidden", false);
            $("#SendBtn").attr("hidden", true);
        }
    }

    function ShowHideButton(message) {
        if (message.trim().length === 0) {
            $("#MicBtn").attr("hidden", false);
            $("#SendBtn").attr("hidden", true);
        } else {
            $("#MicBtn").attr("hidden", true);
            $("#SendBtn").attr("hidden", false);
        }
    }

    $("#chatbox").on("keyup input", function () {
        ShowHideButton($("#chatbox").val());
    });

    $("#SendBtn").click(function () {
        PlayAssistant($("#chatbox").val());
    });

    $("#chatbox").keypress(function (e) {
        if (e.key === "Enter" || e.which === 13) {
            PlayAssistant($("#chatbox").val());
        }
    });
});
