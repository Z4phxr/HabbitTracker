/**
 * Rivio JavaScript
 * Handles habit tracking, navigation, and interactions
 */

// Global variable for habit logs
let logDict = {};

/**
 * Initialize Rivio on page load
 */
document.addEventListener("DOMContentLoaded", () => {
    initializeHabitCells();
    initializeHabitItems();
    initializeMonthCells();
    setupClickHandlers();
});

/**
 * Initialize habit cells for week view
 */
function initializeHabitCells() {
    const cells = document.querySelectorAll(".cell");
    cells.forEach(cell => {
        const key = `${cell.dataset.habit}-${cell.dataset.date}`;
        if (logDict[key]) {
            cell.classList.add("active");
        }
    });
}

/**
 * Initialize habit items for day view
 */
function initializeHabitItems() {
    const items = document.querySelectorAll(".habit-item");
    items.forEach(el => {
        const key = `${el.dataset.habit}-${el.dataset.date}`;
        if (logDict[key]) {
            el.classList.add("done");
        }
    });
}

/**
 * Initialize habit cells for month view
 */
function initializeMonthCells() {
    const cells = document.querySelectorAll(".cell-month");
    cells.forEach(cell => {
        const key = `${cell.dataset.habit}-${cell.dataset.date}`;
        if (logDict[key]) {
            cell.classList.add("active");
        }
    });
}

/**
 * Setup click handlers for navigation arrows and cells
 */
function setupClickHandlers() {
    // Navigation arrows
    document.querySelectorAll('.nav-arrow, .nav-arrow-month').forEach(arrow => {
        arrow.addEventListener('click', function() {
            const dateStr = this.dataset.date;
            if (dateStr) {
                navigateTo(dateStr);
            }
        });
    });

    // Day navigation headers
    document.querySelectorAll('.clickable-day').forEach(th => {
        th.addEventListener('click', function() {
            const dateStr = this.dataset.date;
            if (dateStr) {
                navigateToDayView(dateStr);
            }
        });
    });

    // Habit cells for week view
    document.querySelectorAll('.cell[data-habit]').forEach(cell => {
        cell.addEventListener('click', function() {
            toggleCell(this);
        });
    });

    // Habit cells for month view
    document.querySelectorAll('.cell-month[data-habit]').forEach(cell => {
        cell.addEventListener('click', function() {
            toggleCell(this);
        });
    });

    // Habit items for day view
    document.querySelectorAll('.habit-item[data-habit]').forEach(item => {
        item.addEventListener('click', function() {
            toggleDone(this);
        });
    });

    // Compact dates in sleep views
    document.querySelectorAll('.compact-date[data-date]').forEach(date => {
        date.addEventListener('click', function() {
            const dateStr = this.dataset.date;
            if (dateStr) {
                navigateToDayView(dateStr);
            }
        });
    });
}

/**
 * Toggle habit cell state (week and month views)
 * @param {HTMLElement} elem - The cell element
 */
function toggleCell(elem) {
    const habitId = elem.dataset.habit;
    const date = elem.dataset.date;
    const csrfToken = document.querySelector('[name=csrfmiddlewaretoken]')?.value || 
                      getCookie('csrftoken');
    
    elem.classList.toggle('active');

    fetch("/api/v1/habits/toggle/", {
        method: "POST",
        headers: {
            "Content-Type": "application/json",
            "X-CSRFToken": csrfToken
        },
        body: JSON.stringify({ habit_id: habitId, date: date })
    }).then(res => {
        if (!res.ok) console.error("Failed to save habit log");
    }).catch(console.error);
}

/**
 * Toggle habit done state (day view)
 * @param {HTMLElement} el - The habit item element
 */
function toggleDone(el) {
    const habitId = el.dataset.habit;
    const date = el.dataset.date;
    const csrfToken = document.querySelector('[name=csrfmiddlewaretoken]')?.value || 
                      getCookie('csrftoken');

    el.classList.toggle("done");

    fetch("/api/v1/habits/toggle/", {
        method: "POST",
        headers: {
            "Content-Type": "application/json",
            "X-CSRFToken": csrfToken
        },
        body: JSON.stringify({ habit_id: habitId, date: date })
    }).then(response => {
        if (!response.ok) {
            console.error("Failed to toggle habit log");
        }
    }).catch(err => {
        console.error(err);
    });
}

/**
 * Navigate to a different date in the current view
 * @param {string} startDate - The start date in Y-m-d format
 */
function navigateTo(startDate) {
    const url = new URL(window.location.href);
    const currentPath = window.location.pathname;
    
    // For sleep week view, use 'week' parameter instead of 'start_date'
    if (currentPath.includes('/sleep/week')) {
        url.searchParams.set('week', startDate);
    } else {
        url.searchParams.set('start_date', startDate);
    }
    
    // Preserve current view mode if it exists
    const currentViewMode = url.searchParams.get('view_mode');
    if (currentViewMode) {
        url.searchParams.set('view_mode', currentViewMode);
    }
    
    window.location.href = url.toString();
}

/**
 * Navigate to day view for a specific date
 * @param {string} dateStr - The date in Y-m-d format
 */
function navigateToDayView(dateStr) {
    const currentPath = window.location.pathname;
    
    // Determine section from current path
    let section = 'habits';
    if (currentPath.includes('/sleep/')) {
        section = 'sleep';
    }
    
    window.location.href = `/track/${section}/day/?start_date=${dateStr}`;
}

/**
 * Get CSRF token from cookies
 * @param {string} name - Cookie name
 * @returns {string|null} Cookie value
 */
function getCookie(name) {
    let cookieValue = null;
    if (document.cookie && document.cookie !== '') {
        const cookies = document.cookie.split(';');
        for (let i = 0; i < cookies.length; i++) {
            const cookie = cookies[i].trim();
            if (cookie.substring(0, name.length + 1) === (name + '=')) {
                cookieValue = decodeURIComponent(cookie.substring(name.length + 1));
                break;
            }
        }
    }
    return cookieValue;
}

/**
 * Set log dictionary for initialization
 * @param {Object} logs - Dictionary of habit logs
 */
function setLogDict(logs) {
    logDict = logs;
}

// Export functions for use in templates
window.trackerApp = {
    toggleCell,
    toggleDone,
    navigateTo,
    navigateToDayView,
    setLogDict
};
