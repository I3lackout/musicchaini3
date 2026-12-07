    $('#biographyForm').on('submit', function(e) {
    e.preventDefault(); // Prevent default form submission
    var formData = $(this).serialize(); // Serialize form data

    $.ajax({
        url: '{{ url_for('biography') }}',
        type: 'POST',
        data: formData,
        success: function(response) {
            if (response.success) {
                // Handle success, e.g., show a success message
                alert(response.message);
            }
        },
        error: function(jqXHR, textStatus, errorThrown) {
            // Handle error
            alert('Error: ' + jqXHR.responseJSON.message);
        }
    });
});