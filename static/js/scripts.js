document.addEventListener('DOMContentLoaded', () => {
    // Плавное появление сообщений
    const flashMessages = document.querySelectorAll('.alert');
    flashMessages.forEach((msg, index) => {
        msg.style.opacity = '0';
        setTimeout(() => {
            msg.style.transition = 'opacity 0.5s ease';
            msg.style.opacity = '1';
        }, index * 100);
    });

    // Подтверждение для Reject
    const rejectButtons = document.querySelectorAll('.btn-reject');
    rejectButtons.forEach(button => {
        button.addEventListener('click', (e) => {
            if (!confirm('Are you sure you want to reject this content?')) {
                e.preventDefault();
            }
        });
    });

    // Подтверждение для Delete Campaign
    const deleteButtons = document.querySelectorAll('.btn-danger');
    deleteButtons.forEach(button => {
        button.addEventListener('click', (e) => {
            if (!confirm('Are you sure you want to delete this campaign? This will also delete all related content.')) {
                e.preventDefault();
            }
        });
    });

    // Переключение темы
    const themeToggle = document.getElementById('theme-toggle');
    const body = document.body;
    const isDarkTheme = localStorage.getItem('dark-theme') === 'true';

    if (isDarkTheme) {
        body.classList.add('dark-theme');
        themeToggle.innerHTML = '<i class="fas fa-sun"></i>';
    } else {
        themeToggle.innerHTML = '<i class="fas fa-moon"></i>';
    }

    themeToggle.addEventListener('click', () => {
        body.classList.toggle('dark-theme');
        const isDark = body.classList.contains('dark-theme');
        localStorage.setItem('dark-theme', isDark);
        themeToggle.innerHTML = isDark ? '<i class="fas fa-sun"></i>' : '<i class="fas fa-moon"></i>';
    });
});