$(document).ready(function () {
    window.zaraAppendChat = function (message, rowClass, bubbleClass) {
        var chatBox = document.getElementById("chat-canvas-body");
        if (!chatBox || !message || message.trim() === "") {
            return;
        }

        var row = document.createElement("div");
        row.className = "row " + rowClass + " mb-4";

        var wrapper = document.createElement("div");
        wrapper.className = "width-size";

        var bubble = document.createElement("div");
        bubble.className = bubbleClass;
        bubble.textContent = message;

        wrapper.appendChild(bubble);
        row.appendChild(wrapper);
        chatBox.appendChild(row);

        chatBox.scrollTop = chatBox.scrollHeight;
    };

    // Display Speak Message
    eel.expose(DisplayMessage);
    function DisplayMessage(message) {
        var $li = $(".siri-message li:first");
        if ($li.length > 0) {
            $li.text(message);
            $(".siri-message").textillate("start");
        } else {
            $(".siri-message").text(message);
        }
    }

    // Display hood
    eel.expose(ShowHood);
    function ShowHood() {
        $("#Oval").attr("hidden", false);
        $("#SiriWave").attr("hidden", true);
    }

    eel.expose(senderText);
    function senderText(message) {
        window.zaraAppendChat(message, "justify-content-end", "sender_message");
    }

    eel.expose(receiverText);
    function receiverText(message) {
        window.zaraAppendChat(message, "justify-content-start", "receiver_message");
        var respBox = document.getElementById("LastResponse");
        if (respBox && message && message.trim() !== "") {
            respBox.textContent = message;
            respBox.hidden = false;
        }
    }

    // Hide Loader and display Face Auth animation
    eel.expose(hideLoader);
    function hideLoader() {
        $("#Loader").attr("hidden", true);
        $("#FaceAuth").attr("hidden", false);
    }

    // Hide Face auth and display Face Auth success animation
    eel.expose(hideFaceAuth);
    function hideFaceAuth() {
        $("#FaceAuth").attr("hidden", true);
        $("#FaceAuthSuccess").attr("hidden", false);
    }

    // Hide success and display greeting
    eel.expose(hideFaceAuthSuccess);
    function hideFaceAuthSuccess() {
        $("#FaceAuthSuccess").attr("hidden", true);
        $("#HelloGreet").attr("hidden", false);
    }

    // Hide Start Page and display orb
    eel.expose(hideStart);
    function hideStart() {
        $("#Start").attr("hidden", true);

        setTimeout(function () {
            $("#Oval").addClass("animate__animated animate__zoomIn");
            $("#Oval").attr("hidden", false);
        }, 1000);
    }
});
