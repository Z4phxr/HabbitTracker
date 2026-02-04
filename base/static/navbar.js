/**
 * Navbar utility script
 * Applies dynamic gradients to navbar links
 */

document.addEventListener("DOMContentLoaded", () => {
    // Apply gradients from data attributes to navbar links
    document.querySelectorAll('.navbar-link[data-gradient]').forEach(link => {
        const gradient = link.dataset.gradient;
        if (gradient) {
            link.style.background = gradient;
        }
    });
    
    // Apply gradients to buttons and elements with data-gradient
    document.querySelectorAll('[data-gradient]').forEach(elem => {
        const gradient = elem.dataset.gradient;
        if (gradient && !elem.classList.contains('navbar-link')) {
            elem.style.background = gradient;
        }
    });
});
