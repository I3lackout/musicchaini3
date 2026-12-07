(function () {
  "use strict";

  const MAX_IMAGE_DIM = 1600;
  const COMPRESS_BYTES_THRESHOLD = 1024 * 1024; // 1 MB

  function formatMB(bytes) {
    return (bytes / (1024 * 1024)).toFixed(2) + " MB";
  }

  function compressImageIfLarge(file) {
    return new Promise((resolve) => {
      if (!file || !file.type || !file.type.startsWith("image/")) {
        resolve(file);
        return;
      }
      if (file.size <= COMPRESS_BYTES_THRESHOLD) {
        resolve(file);
        return;
      }

      const img = new Image();
      const objectUrl = URL.createObjectURL(file);
      img.onload = function () {
        URL.revokeObjectURL(objectUrl);
        let width = img.naturalWidth || img.width;
        let height = img.naturalHeight || img.height;
        if (!width || !height) {
          resolve(file);
          return;
        }
        if (width <= MAX_IMAGE_DIM && height <= MAX_IMAGE_DIM && file.size <= 2 * 1024 * 1024) {
          resolve(file);
          return;
        }
        const scale = Math.min(1, MAX_IMAGE_DIM / Math.max(width, height));
        width = Math.max(1, Math.round(width * scale));
        height = Math.max(1, Math.round(height * scale));

        const canvas = document.createElement("canvas");
        canvas.width = width;
        canvas.height = height;
        const ctx = canvas.getContext("2d");
        if (!ctx) {
          resolve(file);
          return;
        }
        ctx.drawImage(img, 0, 0, width, height);
        const outType = file.type === "image/png" ? "image/png" : "image/jpeg";
        canvas.toBlob(
          (blob) => {
            if (!blob || blob.size >= file.size) {
              resolve(file);
              return;
            }
            const ext = outType === "image/png" ? ".png" : ".jpg";
            const base = (file.name || "image").replace(/\.[^.]+$/, "");
            try {
              resolve(new File([blob], base + ext, { type: outType, lastModified: Date.now() }));
            } catch (_e) {
              resolve(file);
            }
          },
          outType,
          0.88
        );
      };
      img.onerror = function () {
        URL.revokeObjectURL(objectUrl);
        resolve(file);
      };
      img.src = objectUrl;
    });
  }

  document.addEventListener("DOMContentLoaded", function () {
    const form = document.getElementById("editTrackForm");
    if (!form) return;

    const submitBtn = document.getElementById("editTrackSubmitBtn");
    const progressWrap = document.getElementById("editTrackUploadProgress");
    const progressBar = document.getElementById("editTrackProgressBar");
    const progressText = document.getElementById("editTrackProgressText");
    const statusTemplate = form.getAttribute("data-status-url-template") || "";

    let submitting = false;

    function setProgress(percent, label, isError) {
      if (!progressWrap) return;
      progressWrap.style.display = "block";
      if (progressBar) {
        const clamped = Math.max(0, Math.min(100, percent));
        progressBar.style.width = clamped + "%";
        progressBar.style.background = isError
          ? "linear-gradient(90deg, #ef4444, #b91c1c)"
          : "linear-gradient(90deg, #ff7b00, #fbbf24)";
      }
      if (progressText) {
        progressText.textContent = label;
        progressText.style.color = isError ? "#f87171" : "#fde68a";
      }
    }

    function pollVideoStatus(jobId, redirectUrl) {
      if (!statusTemplate || !jobId) {
        window.location.href = redirectUrl;
        return;
      }
      const statusUrl = statusTemplate.replace("__JOB_ID__", encodeURIComponent(jobId));
      setProgress(100, "Track metadata saved! Optimizing video on server...", false);

      let attempts = 0;
      const timer = window.setInterval(function () {
        attempts += 1;
        fetch(statusUrl, { headers: { "X-Requested-With": "XMLHttpRequest" } })
          .then((res) => res.json())
          .then((data) => {
            if (data.status === "ready") {
              window.clearInterval(timer);
              setProgress(100, "Video ready! Reloading...", false);
              window.location.href = redirectUrl;
            } else if (data.status === "failed" || attempts >= 150) {
              window.clearInterval(timer);
              window.location.href = redirectUrl;
            }
          })
          .catch(() => {
            if (attempts >= 15) {
              window.clearInterval(timer);
              window.location.href = redirectUrl;
            }
          });
      }, 2000);
    }

    form.addEventListener("submit", async function (event) {
      if (typeof window.FormData === "undefined" || typeof window.XMLHttpRequest === "undefined") {
        return;
      }
      event.preventDefault();
      if (submitting) return;
      submitting = true;

      const origHtml = submitBtn ? submitBtn.innerHTML : "";
      if (submitBtn) {
        submitBtn.disabled = true;
        submitBtn.textContent = "Uploading...";
      }

      try {
        setProgress(5, "Preparing files...", false);
        const fd = new FormData(form);

        const imageFields = ["track_image", "background_image"];
        for (const fieldName of imageFields) {
          const input = form.querySelector('input[type="file"][name="' + fieldName + '"]');
          if (input && input.files && input.files[0]) {
            const optimized = await compressImageIfLarge(input.files[0]);
            fd.set(fieldName, optimized, optimized.name);
          }
        }

        const xhr = new XMLHttpRequest();
        xhr.open("POST", form.getAttribute("action") || window.location.href, true);
        xhr.setRequestHeader("X-Requested-With", "XMLHttpRequest");

        xhr.upload.onprogress = function (e) {
          if (!e.lengthComputable || e.total <= 0) return;
          const pct = Math.min(98, Math.round((e.loaded / e.total) * 100));
          if (pct >= 98) {
            setProgress(99, "Uploaded " + formatMB(e.total) + " — saving on server...", false);
          } else {
            setProgress(pct, "Uploading " + pct + "% (" + formatMB(e.loaded) + " / " + formatMB(e.total) + ")", false);
          }
        };

        xhr.onload = function () {
          let payload = null;
          try {
            payload = JSON.parse(xhr.responseText);
          } catch (_err) {
            payload = null;
          }

          if (xhr.status >= 200 && xhr.status < 300 && payload && payload.success) {
            const redirectUrl = payload.redirect_url || window.location.href;
            if (payload.video_job_id) {
              pollVideoStatus(payload.video_job_id, redirectUrl);
              return;
            }
            setProgress(100, "Track updated! Redirecting...", false);
            window.location.href = redirectUrl;
            return;
          }

          submitting = false;
          if (submitBtn) {
            submitBtn.disabled = false;
            submitBtn.innerHTML = origHtml;
          }
          const errMsg = (payload && payload.error) || ("Upload failed (HTTP " + xhr.status + "). Please try again.");
          setProgress(100, errMsg, true);
        };

        xhr.onerror = function () {
          submitting = false;
          if (submitBtn) {
            submitBtn.disabled = false;
            submitBtn.innerHTML = origHtml;
          }
          setProgress(100, "Network error while uploading. Please try again.", true);
        };

        xhr.send(fd);
      } catch (_err) {
        submitting = false;
        if (submitBtn) {
          submitBtn.disabled = false;
          submitBtn.innerHTML = origHtml;
        }
        setProgress(100, "Could not prepare upload files. Please try again.", true);
      }
    });
  });
})();
