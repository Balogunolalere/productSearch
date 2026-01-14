from app.services.downloader import sanitize_filename

def test_sanitize_filename_simple():
    assert sanitize_filename("Simple Product") == "Simple_Product"

def test_sanitize_filename_special_chars():
    assert sanitize_filename("Product/With\\Bad:Chars") == "Product_With_Bad_Chars"
    assert sanitize_filename("!!!Cool___Product!!!") == "Cool_Product"

def test_sanitize_filename_empty():
    assert sanitize_filename("") == "unknown_product"
    assert sanitize_filename(None) == "unknown_product"

def test_sanitize_filename_numbers():
    assert sanitize_filename(123) == "123"
