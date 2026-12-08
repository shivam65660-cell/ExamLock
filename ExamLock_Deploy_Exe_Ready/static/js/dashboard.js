// Dashboard helpers intentionally kept separate for the scripting-project structure.
document.querySelectorAll('.data-table tbody tr').forEach((row) => {
  row.addEventListener('mouseenter', () => row.classList.add('row-active'));
  row.addEventListener('mouseleave', () => row.classList.remove('row-active'));
});
