document.addEventListener('DOMContentLoaded', function () {
  const buttons = document.querySelectorAll('button[type=submit]');
  buttons.forEach(function (button) {
    button.addEventListener('click', function () {
      button.textContent = 'Processing...';
      setTimeout(function () {
        button.textContent = button.dataset.original || button.textContent;
      }, 900);
    });
  });
});
