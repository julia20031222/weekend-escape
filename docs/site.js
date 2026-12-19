(function () {
  const cfg = window.SITE_CONFIG || {};

  // 自動判斷 GitHub 專案（username.github.io/repo/）
  let github = cfg.github;
  if (!github && location.hostname.endsWith(".github.io")) {
    const user = location.hostname.split(".")[0];
    const repo = location.pathname.split("/").filter(Boolean)[0];
    if (repo) github = `${user}/${repo}`;
  }

  const links = {
    github: github ? `https://github.com/${github}` : "",
    colab: github
      ? `https://colab.research.google.com/github/${github}/blob/main/notebooks/weekend_escape_colab.ipynb`
      : "",
    demo: cfg.hfSpace ? `https://huggingface.co/spaces/${cfg.hfSpace}` : "app.html",
    webapp: "app.html",
  };

  document.querySelectorAll("[data-link]").forEach((a) => {
    const url = links[a.dataset.link];
    if (url) {
      a.href = url;
      const t = a.querySelector(".url");
      if (t) t.textContent = url;
    } else {
      a.classList.add("disabled");
      a.removeAttribute("href");
      a.title = "尚未設定：請編輯 docs/config.js";
    }
  });

  // YouTube
  const box = document.getElementById("video");
  const m = (cfg.youtube || "").match(/(?:youtu\.be\/|v=|shorts\/|embed\/)([\w-]{11})/);
  if (m) {
    box.innerHTML = `<iframe src="https://www.youtube.com/embed/${m[1]}" title="週末小逃跑 介紹影片"
      allow="accelerometer; clipboard-write; encrypted-media; gyroscope; picture-in-picture" allowfullscreen></iframe>`;
    const a = document.getElementById("video-link");
    a.href = `https://youtu.be/${m[1]}`;
    a.textContent = `https://youtu.be/${m[1]}`;
  }

  // 還沒放的截圖顯示提示框
  document.querySelectorAll("img[data-todo]").forEach((img) => {
    const show = () => {
      const d = document.createElement("div");
      d.className = "todo-shot";
      d.innerHTML = `<b>📸 待補截圖</b><span>${img.dataset.todo}</span><code>docs/images/${img
        .getAttribute("src")
        .split("/")
        .pop()}</code>`;
      img.replaceWith(d);
    };
    if (img.complete && img.naturalWidth === 0) show();
    else img.addEventListener("error", show);
  });

  // 圖片點擊放大
  const lb = document.getElementById("lightbox");
  document.querySelectorAll("figure img").forEach((img) =>
    img.addEventListener("click", () => {
      lb.querySelector("img").src = img.src;
      lb.classList.add("open");
    })
  );
  lb.addEventListener("click", () => lb.classList.remove("open"));
})();
