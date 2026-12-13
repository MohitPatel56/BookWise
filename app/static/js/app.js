/**
 * BookWise client-side enhancements:
 * - Subtle top progress bar on link navigation and form submission
 * - Interactive 3D hardcover book tilt & spine inspection
 * - Graceful fallback cover handling when an external image fails to load
 * - Review character counter
 */

(function () {
  "use strict";

  const navProgress = document.getElementById("bw-nav-progress");

  if (navProgress) {
    document.addEventListener("click", function (event) {
      const link = event.target.closest("a[href]");
      if (
        link &&
        link.hostname === window.location.hostname &&
        !link.getAttribute("href").startsWith("#") &&
        link.target !== "_blank"
      ) {
        navProgress.classList.add("is-active");
      }
    });

    document.addEventListener("submit", function () {
      navProgress.classList.add("is-active");
    });
  }

  // Interactive 3D Hardcover Book Tilt on Book Detail page
  const prefersReduced =
    window.matchMedia &&
    window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  const book3d = document.getElementById("bw-book-3d");
  const toggle3dBtn = document.getElementById("bw-toggle-3d-angle");

  if (book3d && !prefersReduced) {
    let baseRotateY = -18;
    let baseRotateX = 4;

    book3d.addEventListener("mousemove", function (event) {
      const rect = book3d.getBoundingClientRect();
      const relX = (event.clientX - rect.left) / rect.width - 0.5;
      const relY = (event.clientY - rect.top) / rect.height - 0.5;
      const rotY = baseRotateY + relX * 36;
      const rotX = baseRotateX - relY * 18;
      book3d.style.transform = `rotateY(${rotY.toFixed(1)}deg) rotateX(${rotX.toFixed(1)}deg)`;
    });

    book3d.addEventListener("mouseleave", function () {
      book3d.style.transform = `rotateY(${baseRotateY}deg) rotateX(${baseRotateX}deg)`;
    });

    if (toggle3dBtn) {
      toggle3dBtn.addEventListener("click", function () {
        const inspected = book3d.classList.toggle("is-inspected");
        baseRotateY = inspected ? 24 : -18;
        baseRotateX = inspected ? 5 : 4;
        book3d.style.transform = `rotateY(${baseRotateY}deg) rotateX(${baseRotateX}deg)`;
        toggle3dBtn.setAttribute("aria-pressed", inspected ? "true" : "false");
      });
    }
  } else if (book3d && toggle3dBtn) {
    toggle3dBtn.addEventListener("click", function () {
      const inspected = book3d.classList.toggle("is-inspected");
      toggle3dBtn.setAttribute("aria-pressed", inspected ? "true" : "false");
    });
  }

  // Review textarea character counter
  const reviewBox = document.getElementById("review_text");
  const reviewCounter = document.getElementById("review-char-count");
  if (reviewBox && reviewCounter) {
    const updateCounter = function () {
      reviewCounter.textContent = reviewBox.value.length + " / 2000 characters";
    };
    updateCounter();
    reviewBox.addEventListener("input", updateCounter);
  }
})();

function handleBookCoverError(imgElement) {
  if (!imgElement) return;
  imgElement.style.display = "none";
  const fallback = imgElement.nextElementSibling;
  if (fallback && fallback.classList.contains("bw-cover-fallback")) {
    fallback.classList.remove("d-none");
  }
}
