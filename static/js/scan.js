const dropZone = document.getElementById('drop-zone');
const fileInput = document.getElementById('file-input');
const preview = document.getElementById('image-preview');
const uploadContent = document.getElementById('upload-content');
const submitBtn = document.getElementById('submit-btn');
const form = document.getElementById('upload-form');

// Click to upload
dropZone.addEventListener('click', () => fileInput.click());

// Drag and drop events
dropZone.addEventListener('dragover', (e) => {
    e.preventDefault();
    dropZone.style.borderColor = '#047857'; // Green highlight
    dropZone.style.backgroundColor = '#ecfdf5';
});

dropZone.addEventListener('dragleave', () => {
    dropZone.style.borderColor = '#ccc';
    dropZone.style.backgroundColor = '#f9fafb';
});

dropZone.addEventListener('drop', (e) => {
    e.preventDefault();
    dropZone.style.borderColor = '#ccc';
    dropZone.style.backgroundColor = '#f9fafb';
    const file = e.dataTransfer.files[0];
    if (file && file.type.startsWith('image/')) {
        fileInput.files = e.dataTransfer.files;
        showPreview(file);
    }
});

// Handle file selection via click
fileInput.addEventListener('change', (e) => {
    const file = e.target.files[0];
    if (file) showPreview(file);
});

// Show image preview
function showPreview(file) {
    const reader = new FileReader();
    reader.onload = (e) => {
        preview.src = e.target.result;
        preview.style.display = 'block';
        uploadContent.style.display = 'none';
        submitBtn.disabled = false; // Enable button
    };
    reader.readAsDataURL(file);
}

// Show loading spinner on submit
form.addEventListener('submit', () => {
    submitBtn.innerHTML = '⏳ Analyzing... Please wait';
    submitBtn.style.opacity = '0.7';
    submitBtn.disabled = true;
});