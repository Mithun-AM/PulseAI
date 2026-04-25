// ===========================================
// File Upload Handler - Connected to Real ML API
// ===========================================

document.addEventListener('DOMContentLoaded', function () {
    const uploadZone = document.getElementById('uploadZone');
    const fileInput = document.getElementById('fileInput');
    const uploadInstructions = document.getElementById('uploadInstructions');
    const processingOverlay = document.getElementById('processingOverlay');
    const imagePreview = document.getElementById('imagePreview');
    const uploadedImage = document.getElementById('uploadedImage');
    const removeImageBtn = document.getElementById('removeImage');
    const progressBar = document.getElementById('progressBar');

    // Results elements
    const placeholderState = document.getElementById('placeholderState');
    const analysisResults = document.getElementById('analysisResults');
    const classificationText = document.getElementById('classificationText');
    const classificationDesc = document.getElementById('classificationDesc');

    // Drag and drop handlers
    uploadZone.addEventListener('dragover', (e) => {
        e.preventDefault();
        uploadZone.classList.add('border-black', 'dark:border-white', 'bg-primary/10');
    });

    uploadZone.addEventListener('dragleave', () => {
        uploadZone.classList.remove('border-black', 'dark:border-white', 'bg-primary/10');
    });

    uploadZone.addEventListener('drop', (e) => {
        e.preventDefault();
        uploadZone.classList.remove('border-black', 'dark:border-white', 'bg-primary/10');
        const files = e.dataTransfer.files;
        if (files.length > 0) handleFileUpload(files[0]);
    });

    // Click to upload
    uploadZone.addEventListener('click', (e) => {
        if (e.target.closest('#removeImage') || e.target.closest('label')) return;
        fileInput.click();
    });

    fileInput.addEventListener('change', (e) => {
        if (e.target.files.length > 0) handleFileUpload(e.target.files[0]);
    });

    removeImageBtn.addEventListener('click', (e) => {
        e.stopPropagation();
        resetUploadState();
    });

    // ===========================
    // Handle file upload
    // ===========================
    function handleFileUpload(file) {
        const validExts = ['jpg', 'jpeg', 'png', 'pdf', 'csv', 'npy'];
        const ext = file.name.split('.').pop().toLowerCase();
        if (!validExts.includes(ext)) {
            alert('Please upload a valid file (JPG, PNG, CSV, or NPY)');
            return;
        }

        // Show image preview for image files (stays visible under scan overlay)
        if (file.type.startsWith('image/')) {
            const reader = new FileReader();
            reader.onload = (e) => {
                uploadedImage.src = e.target.result;
                imagePreview.classList.remove('hidden');
            };
            reader.readAsDataURL(file);
        }

        // Show scanning overlay ON TOP of the image preview
        uploadInstructions.classList.add('hidden');
        processingOverlay.classList.remove('hidden');
        progressBar.style.width = '0%';

        // Upload to server
        const formData = new FormData();
        formData.append('file', file);
        
        const nameInput = document.getElementById('patientName');
        if (nameInput && nameInput.value) {
            formData.append('name', nameInput.value);
        }

        const emailInput = document.getElementById('patientEmail');
        if (emailInput && emailInput.value) {
            formData.append('email', emailInput.value);
        }

        const phoneInput = document.getElementById('patientPhone');
        if (phoneInput && phoneInput.value) {
            formData.append('phone', phoneInput.value);
        }

        // Animate progress bar while uploading
        let progress = 0;
        const progressInterval = setInterval(() => {
            progress = Math.min(progress + 1, 85);
            progressBar.style.width = progress + '%';
        }, 200);

        fetch('/api/upload', {
            method: 'POST',
            body: formData
        })
            .then(res => {
                clearInterval(progressInterval);
                progressBar.style.width = '100%';
                if (!res.ok) return res.json().then(d => { throw new Error(d.error || 'Upload failed'); });
                return res.json();
            })
            .then(data => {
                setTimeout(() => {
                    processingOverlay.classList.add('hidden');
                    if (typeof lastAnalysisId !== 'undefined') { window.lastAnalysisId = data.id; lastAnalysisId = data.id; }
                    displayResults(data);
                }, 500);
            })
            .catch(error => {
                clearInterval(progressInterval);
                handleError(error);
            });
    }

    // ===========================
    // Display results
    // ===========================
    function displayResults(data) {
        placeholderState.classList.add('hidden');
        analysisResults.classList.remove('hidden');
        analysisResults.classList.add('animate-fade-in-up');

        // Classification Headline (Prioritize AI Summary over raw model title)
        classificationText.textContent = data.summary || data.classification;
        classificationText.classList.remove('text-4xl');
        classificationText.classList.add('text-2xl', 'leading-relaxed'); // Use 2xl for longer summary text
        
        classificationDesc.textContent = "Diagnostic Interpretation — Clinical Review";

        // Hide summaryBox as it is now redundant with the headline
        var summaryBox = document.getElementById('summaryBox');
        if (summaryBox) {
            summaryBox.classList.add('hidden');
        }

        // --- Segmentation Plot ---
        var segPlotEl = document.getElementById('segmentationPlot');
        var segCard = document.getElementById('segmentationCard');
        if (data.segmentation_plot && segPlotEl && segCard) {
            segPlotEl.src = 'data:image/png;base64,' + data.segmentation_plot;
            segCard.classList.remove('hidden');
        }

        // --- AI Description (full) ---
        var aiDescEl = document.getElementById('aiDescription');
        var aiCard = document.getElementById('aiDescriptionCard');
        if (data.ai_description && aiDescEl && aiCard) {
            aiDescEl.textContent = data.ai_description;
            aiCard.classList.remove('hidden');
        }


        // --- Predicted Code Badge ---
        var codeEl = document.getElementById('predictedCode');
        if (data.predicted_code && codeEl) {
            codeEl.textContent = data.predicted_code;
            codeEl.classList.remove('hidden');
        }

        // --- Show Share Section ---
        var shareSection = document.getElementById('shareSection');
        if (shareSection) shareSection.classList.remove('hidden');

        // --- Download Report Button ---
        var dlBtn = document.getElementById('downloadReportBtn');
        if (data.report_url && dlBtn) {
            dlBtn.href = data.report_url;
            dlBtn.classList.remove('hidden');
        }

        // --- Store results globally for copy function ---
        window._lastAnalysisData = data;
    }

    // ===========================
    // Reset state
    // ===========================
    function resetUploadState() {
        imagePreview.classList.add('hidden');
        uploadedImage.src = '';
        fileInput.value = '';
        uploadInstructions.classList.remove('hidden');
        placeholderState.classList.remove('hidden');
        analysisResults.classList.add('hidden');
        progressBar.style.width = '0%';

        // Hide sections
        var ids = ['segmentationCard', 'aiDescriptionCard', 'top5Card', 'shareSection', 'summaryBox', 'downloadReportBtn'];
        ids.forEach(function (id) {
            var el = document.getElementById(id);
            if (el) el.classList.add('hidden');
        });
        var codeEl = document.getElementById('predictedCode');
        if (codeEl) codeEl.classList.add('hidden');
    }

    function handleError(error) {
        console.error('Error:', error);
        alert(error.message || 'An error occurred during analysis. Please try again.');
        processingOverlay.classList.add('hidden');
        uploadInstructions.classList.remove('hidden');
        resetUploadState();
    }
});
