(function () {
  const chatBox = document.getElementById("chat");
  const form = document.getElementById("chat-form");
  const input = document.getElementById("msg");

  // Connect using the server-provided client to avoid version mismatch
  const socket = io({ transports: ["websocket", "polling"] });

  socket.on("connect", () => {
    socket.emit("join", { room: ROOM });
  });

  socket.on("connected", () => {
    // no-op for now
  });

  socket.on("system", (payload) => {
    const p = document.createElement("div");
    p.className = "sys";
    p.textContent = payload.text;
    chatBox.appendChild(p);
    chatBox.scrollTop = chatBox.scrollHeight;
  });

  socket.on("chat_message", (payload) => {
    const row = document.createElement("div");
    row.className = "msg";
    const nick = document.createElement("span");
    nick.className = "nick";
    nick.style.color = payload.color || "#000";
    nick.textContent = payload.username + ": ";
    const text = document.createElement("span");
    text.textContent = payload.text;
    row.appendChild(nick);
    row.appendChild(text);
    chatBox.appendChild(row);
    chatBox.scrollTop = chatBox.scrollHeight;
  });

  form.addEventListener("submit", (e) => {
    e.preventDefault();
    const text = input.value.trim();
    if (!text) return;
    socket.emit("chat_message", { room: ROOM, text });
    input.value = "";
  });

  window.addEventListener("beforeunload", () => {
    socket.emit("leave", { room: ROOM });
  });
})();