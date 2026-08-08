"""
Test cases for complete product edit functionality in ProductsAdmin.html
Tests that all fields in the edit dialog can modify/govern data on Product_Detail_Page.html

Created: December 17, 2025
"""

import pytest
import json
from datetime import datetime

# Quarantined: requires selenium_driver/api_client/test_product fixtures that
# are never defined anywhere in this repo (no conftest.py provides them).
# Orphaned/aspirational test file.
pytestmark = pytest.mark.skip(reason="undefined fixtures (selenium_driver/api_client/test_product) never provided by any conftest.py")


class TestCompleteProductEdit:
    """Test complete product edit functionality"""
    
    def test_edit_modal_has_all_required_fields(self, selenium_driver):
        """
        Test: Edit modal contains all fields needed to govern Product_Detail_Page data
        
        Fields required:
        - name (title)
        - price
        - short_description
        - description (full)
        - ingredients
        - shipping
        - image_url (main image)
        - thumbnails (4)
        - feature_image
        - youtube_url
        - youtube_title
        - youtube_description
        - benefits (array)
        - faq (array)
        """
        driver = selenium_driver
        driver.get('http://localhost:5000/ProductsAdmin.html')
        
        # Wait for products to load
        driver.implicitly_wait(5)
        
        # Click edit button on first product
        edit_button = driver.find_element('css selector', 'button[title="Edit"]')
        edit_button.click()
        
        # Wait for modal to appear
        driver.implicitly_wait(2)
        
        # Check all required fields exist
        required_fields = [
            'detailedTitle',
            'detailedPrice',
            'detailedShortDescription',
            'detailedDescription',
            'detailedIngredients',
            'detailedShipping',
            'detailedMainImageFile',
            'detailedThumb1File',
            'detailedThumb2File',
            'detailedThumb3File',
            'detailedThumb4File',
            'detailedFeatureImageFile',
            'detailedYoutubeUrl',
            'detailedYoutubeTitle',
            'detailedYoutubeDesc',
            'detailedAddBenefitBtn',
            'detailedAddFaqBtn'
        ]
        
        for field_id in required_fields:
            element = driver.find_element('id', field_id)
            assert element is not None, f"Field {field_id} not found in edit modal"
        
        print("✅ All required fields present in edit modal")
    
    
    def test_full_description_field_saves_correctly(self, api_client, test_product):
        """Test that full description field saves and loads correctly"""
        product_id = test_product['id']
        
        full_description = "This is a comprehensive full description of the product. " \
                          "It contains detailed information about the product features, " \
                          "benefits, and usage instructions."
        
        # Update product with full description
        response = api_client.put(
            f'/api/admin/products/{product_id}',
            json={
                'name': test_product['name'],
                'price': test_product['price'],
                'description': full_description,
                'short_description': 'Short desc'
            }
        )
        
        assert response.status_code == 200
        
        # Verify the description was saved
        response = api_client.get(f'/api/products/{product_id}')
        assert response.status_code == 200
        
        data = response.get_json()
        product = data['product']
        
        assert product['description'] == full_description
        print("✅ Full description saves correctly")
    
    
    def test_all_text_fields_update_correctly(self, api_client, test_product):
        """Test that all text fields can be updated via the edit dialog"""
        product_id = test_product['id']
        
        updated_data = {
            'name': 'Updated Product Name',
            'price': 999.99,
            'short_description': 'Updated short description',
            'description': 'Updated full description with more details',
            'ingredients': '100% Pure Goods, Organic Ingredients',
            'shipping': 'Ships within 24 hours. Free shipping over ₹999.',
            'youtube_url': 'https://www.youtube.com/embed/test123',
            'youtube_title': 'Product Demo Video',
            'youtube_description': 'Watch how to use this amazing product'
        }
        
        # Update product
        response = api_client.put(
            f'/api/admin/products/{product_id}',
            json=updated_data
        )
        
        assert response.status_code == 200
        
        # Verify all fields were updated
        response = api_client.get(f'/api/products/{product_id}')
        data = response.get_json()
        product = data['product']
        
        assert product['name'] == updated_data['name']
        assert product['price'] == updated_data['price']
        assert product['short_description'] == updated_data['short_description']
        assert product['description'] == updated_data['description']
        assert product['ingredients'] == updated_data['ingredients']
        assert product['shipping'] == updated_data['shipping']
        assert product['youtube_url'] == updated_data['youtube_url']
        assert product['youtube_title'] == updated_data['youtube_title']
        assert product['youtube_description'] == updated_data['youtube_description']
        
        print("✅ All text fields update correctly")
    
    
    def test_benefits_array_saves_correctly(self, api_client, test_product):
        """Test that benefits array saves and loads correctly"""
        product_id = test_product['id']
        
        benefits = [
            {
                'title': 'Builds strong natural immunity',
                'description': 'Packed with antioxidants'
            },
            {
                'title': 'Helps maintain healthy weight',
                'description': 'Supports metabolism'
            },
            {
                'title': 'Glowing skin from inside',
                'description': 'High pollen content'
            },
            {
                'title': 'Gut-friendly natural healer',
                'description': 'Aids digestion'
            }
        ]
        
        # Update product with benefits
        response = api_client.put(
            f'/api/admin/products/{product_id}',
            json={
                'name': test_product['name'],
                'price': test_product['price'],
                'benefits': benefits
            }
        )
        
        assert response.status_code == 200
        
        # Verify benefits were saved
        response = api_client.get(f'/api/products/{product_id}')
        data = response.get_json()
        product = data['product']
        
        assert 'benefits' in product
        assert len(product['benefits']) == 4
        assert product['benefits'][0]['title'] == benefits[0]['title']
        assert product['benefits'][1]['description'] == benefits[1]['description']
        
        print("✅ Benefits array saves correctly")
    
    
    def test_faq_array_saves_correctly(self, api_client, test_product):
        """Test that FAQ array saves and loads correctly"""
        product_id = test_product['id']
        
        faq = [
            {
                'question': 'Why is this goods considered more beneficial?',
                'answer': 'It is made by skilled hands from medicinal plants.'
            },
            {
                'question': 'Can I use it on my skin directly?',
                'answer': 'Yes, absolutely! It has antibacterial properties.'
            },
            {
                'question': 'How should I consume it for weight management?',
                'answer': 'Mix with warm water and lemon in the morning.'
            }
        ]
        
        # Update product with FAQ
        response = api_client.put(
            f'/api/admin/products/{product_id}',
            json={
                'name': test_product['name'],
                'price': test_product['price'],
                'faq': faq
            }
        )
        
        assert response.status_code == 200
        
        # Verify FAQ was saved
        response = api_client.get(f'/api/products/{product_id}')
        data = response.get_json()
        product = data['product']
        
        assert 'faq' in product
        assert len(product['faq']) == 3
        assert product['faq'][0]['question'] == faq[0]['question']
        assert product['faq'][2]['answer'] == faq[2]['answer']
        
        print("✅ FAQ array saves correctly")
    
    
    def test_thumbnails_array_saves_correctly(self, api_client, test_product):
        """Test that thumbnail array saves and loads correctly"""
        product_id = test_product['id']
        
        thumbnails = [
            '/uploads/products/thumb1.jpg',
            '/uploads/products/thumb2.jpg',
            '/uploads/products/thumb3.jpg',
            '/uploads/products/thumb4.jpg'
        ]
        
        # Update product with thumbnails
        response = api_client.put(
            f'/api/admin/products/{product_id}',
            json={
                'name': test_product['name'],
                'price': test_product['price'],
                'thumbnails': thumbnails
            }
        )
        
        assert response.status_code == 200
        
        # Verify thumbnails were saved
        response = api_client.get(f'/api/products/{product_id}')
        data = response.get_json()
        product = data['product']
        
        assert 'thumbnails' in product
        assert len(product['thumbnails']) == 4
        assert product['thumbnails'][0] == thumbnails[0]
        assert product['thumbnails'][3] == thumbnails[3]
        
        print("✅ Thumbnails array saves correctly")
    
    
    def test_feature_image_saves_correctly(self, api_client, test_product):
        """Test that feature image saves and loads correctly"""
        product_id = test_product['id']
        
        feature_image = '/uploads/products/feature_kombu_benefits.jpg'
        
        # Update product with feature image
        response = api_client.put(
            f'/api/admin/products/{product_id}',
            json={
                'name': test_product['name'],
                'price': test_product['price'],
                'feature_image': feature_image
            }
        )
        
        assert response.status_code == 200
        
        # Verify feature image was saved
        response = api_client.get(f'/api/products/{product_id}')
        data = response.get_json()
        product = data['product']
        
        assert product.get('feature_image') == feature_image
        
        print("✅ Feature image saves correctly")
    
    
    def test_complete_product_update_all_fields(self, api_client, test_product):
        """
        Integration test: Update ALL fields at once and verify everything saves
        This simulates a complete edit from the admin panel
        """
        product_id = test_product['id']
        
        complete_update = {
            'name': 'Complete Test Product',
            'price': 1299.99,
            'short_description': 'Brief summary for listing',
            'description': 'Complete detailed description with all information about the product',
            'ingredients': '100% Raw Hill Goods, Ceylon Cinnamon',
            'shipping': 'Free shipping on orders over ₹999. Ships within 24 hours.',
            'image_url': '/uploads/products/main_image.jpg',
            'thumbnails': [
                '/uploads/products/thumb1.jpg',
                '/uploads/products/thumb2.jpg',
                '/uploads/products/thumb3.jpg',
                '/uploads/products/thumb4.jpg'
            ],
            'feature_image': '/uploads/products/feature.jpg',
            'youtube_url': 'https://www.youtube.com/embed/abc123',
            'youtube_title': 'Product Story Video',
            'youtube_description': 'Watch our journey from forest to your home',
            'benefits': [
                {'title': 'Benefit 1', 'description': 'Description 1'},
                {'title': 'Benefit 2', 'description': 'Description 2'},
                {'title': 'Benefit 3', 'description': 'Description 3'},
                {'title': 'Benefit 4', 'description': 'Description 4'}
            ],
            'faq': [
                {'question': 'Question 1?', 'answer': 'Answer 1'},
                {'question': 'Question 2?', 'answer': 'Answer 2'},
                {'question': 'Question 3?', 'answer': 'Answer 3'}
            ]
        }
        
        # Update product with all fields
        response = api_client.put(
            f'/api/admin/products/{product_id}',
            json=complete_update
        )
        
        assert response.status_code == 200
        
        # Verify everything was saved correctly
        response = api_client.get(f'/api/products/{product_id}')
        data = response.get_json()
        product = data['product']
        
        # Verify all fields
        assert product['name'] == complete_update['name']
        assert product['price'] == complete_update['price']
        assert product['short_description'] == complete_update['short_description']
        assert product['description'] == complete_update['description']
        assert product['ingredients'] == complete_update['ingredients']
        assert product['shipping'] == complete_update['shipping']
        assert product['image_url'] == complete_update['image_url']
        assert product['thumbnails'] == complete_update['thumbnails']
        assert product['feature_image'] == complete_update['feature_image']
        assert product['youtube_url'] == complete_update['youtube_url']
        assert product['youtube_title'] == complete_update['youtube_title']
        assert product['youtube_description'] == complete_update['youtube_description']
        assert len(product['benefits']) == 4
        assert len(product['faq']) == 3
        
        print("✅ Complete product update with all fields successful")
    
    
    def test_product_detail_page_displays_edited_data(self, selenium_driver, api_client, test_product):
        """
        End-to-end test: Edit product in admin, then verify changes appear on Product_Detail_Page
        """
        driver = selenium_driver
        product_id = test_product['id']
        product_slug = test_product.get('slug', 'test-product')
        
        # Update product with new data
        updated_data = {
            'name': 'E2E Test Product',
            'price': 899.99,
            'description': 'This is the E2E test description that should appear on the detail page.',
            'short_description': 'E2E short description',
            'ingredients': 'Test Ingredients: 100% Pure',
            'shipping': 'Test Shipping: Ships in 24 hours'
        }
        
        response = api_client.put(
            f'/api/admin/products/{product_id}',
            json=updated_data
        )
        
        assert response.status_code == 200
        
        # Visit the product detail page
        driver.get(f'http://localhost:5000/Product_Detail_Page.html?product={product_slug}')
        driver.implicitly_wait(5)
        
        # Verify the updated data appears on the page
        title_element = driver.find_element('id', 'productTitle')
        assert updated_data['name'] in title_element.text
        
        price_element = driver.find_element('id', 'productPrice')
        assert '899.99' in price_element.text
        
        desc_element = driver.find_element('id', 'productDescription')
        assert updated_data['description'] in desc_element.text
        
        print("✅ E2E test: Product edits appear correctly on detail page")


@pytest.fixture
def test_product(api_client):
    """Create a test product for editing"""
    response = api_client.post('/api/admin/products', json={
        'name': 'Test Product for Editing',
        'price': 799.99,
        'sku': 'TEST-EDIT-001',
        'short_description': 'Test product',
        'stock_quantity': 100,
        'is_active': True
    })
    
    assert response.status_code == 200 or response.status_code == 201
    data = response.get_json()
    product = data.get('product')
    
    yield product
    
    # Cleanup
    try:
        api_client.delete(f'/api/admin/products/{product["id"]}')
    except:
        pass


if __name__ == '__main__':
    print("Running Complete Product Edit Tests...")
    pytest.main([__file__, '-v', '--tb=short'])
