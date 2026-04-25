// ===========================================
// Admin Panel JavaScript
// ===========================================

document.addEventListener('DOMContentLoaded', function () {
    loadStats();
});

// Load dashboard statistics
function loadStats() {
    fetch('/admin/api/stats')
        .then(res => res.json())
        .then(data => {
            document.getElementById('statTotal').textContent = data.total_analyses;
            document.getElementById('statCompleted').textContent = data.completed;
            document.getElementById('statFailed').textContent = data.failed;
        })
        .catch(err => console.error('Error loading stats:', err));
}

// View analysis details
function viewAnalysis(id) {
    fetch(`/api/analysis/${id}`)
        .then(res => res.json())
        .then(data => {
            const modal = document.getElementById('viewModal');
            const content = document.getElementById('modalContent');

            content.innerHTML = `
                <div class="space-y-3">
                    <div class="flex justify-between py-2 border-b border-primary/20">
                        <span class="text-xs font-bold uppercase opacity-50">File</span>
                        <span class="text-sm">${data.original_filename}</span>
                    </div>
                    <div class="flex justify-between py-2 border-b border-primary/20">
                        <span class="text-xs font-bold uppercase opacity-50">Condition</span>
                        <span class="text-sm font-bold">${data.summary || data.classification || '--'}</span>
                    </div>
                    <div class="flex justify-between py-2 border-b border-primary/20">
                        <span class="text-xs font-bold uppercase opacity-50">Status</span>
                        <span class="text-sm">${data.status}</span>
                    </div>
                    <div class="py-2 border-b border-primary/20">
                        <span class="text-xs font-bold uppercase opacity-50 block mb-1">Detailed Analysis</span>
                        <p class="text-sm text-slate-600">${data.ai_description || '--'}</p>
                    </div>
                    <div class="flex justify-between py-2">
                        <span class="text-xs font-bold uppercase opacity-50">Date</span>
                        <span class="text-sm">${data.created_at}</span>
                    </div>
                </div>
            `;

            modal.classList.remove('hidden');
        })
        .catch(err => {
            console.error('Error loading analysis:', err);
            alert('Failed to load analysis details');
        });
}

// Close modal
function closeModal() {
    document.getElementById('viewModal').classList.add('hidden');
}

// Delete analysis
function deleteAnalysis(id) {
    if (!confirm('Are you sure you want to delete this analysis? This action cannot be undone.')) return;

    fetch(`/admin/api/analysis/${id}`, { method: 'DELETE' })
        .then(res => res.json())
        .then(data => {
            // Remove row from table
            const row = document.getElementById(`row-${id}`);
            if (row) {
                row.style.transition = 'opacity 0.3s, transform 0.3s';
                row.style.opacity = '0';
                row.style.transform = 'translateX(20px)';
                setTimeout(() => row.remove(), 300);
            }
            loadStats();
        })
        .catch(err => {
            console.error('Error deleting analysis:', err);
            alert('Failed to delete analysis');
        });
}

// Refresh data
function refreshData() {
    location.reload();
}

// Export as CSV
function exportCSV() {
    fetch('/admin/api/analyses')
        .then(res => res.json())
        .then(analyses => {
            const headers = ['ID', 'Filename', 'Classification', 'Status', 'Date'];
            const rows = analyses.map(a => [
                a.id,
                a.original_filename,
                a.classification || '',
                a.status,
                a.created_at
            ]);

            let csv = headers.join(',') + '\n';
            rows.forEach(row => {
                csv += row.map(cell => `"${cell}"`).join(',') + '\n';
            });

            const blob = new Blob([csv], { type: 'text/csv' });
            const url = URL.createObjectURL(blob);
            const a = document.createElement('a');
            a.href = url;
            a.download = `ecg_analyses_${new Date().toISOString().split('T')[0]}.csv`;
            a.click();
            URL.revokeObjectURL(url);
        })
        .catch(err => {
            console.error('Error exporting CSV:', err);
            alert('Failed to export data');
        });
}

// Close modal on Escape key
document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') closeModal();
});
