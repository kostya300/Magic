// frontend/src/pages/ProductPage.js
import { useState, useEffect, useRef } from 'react';
import { useParams, Link, useNavigate } from 'react-router-dom';
import { authFetch, isAuthenticated } from '../utils/authUtils';
import { Newsletter } from '../components/componentsforgeneralpage_js';
import { Brands} from "../components/componentsforgeneralpage_js";
import { Header, Footer } from '../components/componentsforgeneralpage_js';
import '../styles/components/productPage/ProductPageCard.css';
import '../styles/components/generalpagecss/Brands.css';
import '../styles/components/productPage/Breadcrumb.css';
import '../styles/components/productPage/Gallery.css';
import '../styles/components/productPage/ProductInfo.css';
import '../styles/components/productPage/Tabs.css';
import '../styles/components/productPage/RelatedProducts.css';

import Breadcrumb from '../components/ProductPageComponents/Breadcrumb';
import Gallery from '../components/ProductPageComponents/Gallery';
import ProductInfo from '../components/ProductPageComponents/ProductInfo';
import Tabs from '../components/ProductPageComponents/Tabs';
import RelatedProducts from '../components/ProductPageComponents/RelatedProducts';

function ProductPage() {
    const { productId } = useParams();
    const navigate = useNavigate();
    const qtyRef = useRef(1);
    const [product, setProduct] = useState(null);
    const [relatedProducts, setRelatedProducts] = useState([]);
    const [reviews, setReviews] = useState([]);
    const [likedReviews, setLikedReviews] = useState({});
    const [loading, setLoading] = useState(true);
    const [cartCount, setCartCount] = useState(0);

    useEffect(() => {
        const fetchData = async () => {
            try {
                const [productRes, categoriesRes] = await Promise.all([
                    fetch(`/products/${productId}/`),
                    fetch('/categories/')
                ]);

                const [productData, categoriesData] = await Promise.all([
                    productRes.json(),
                    categoriesRes.json()
                ]);

                // Convert specs object to array format for Tabs component
                let specsArray = [];
                if (productData.specs && typeof productData.specs === 'object') {
                    specsArray = Object.entries(productData.specs).map(([key, value]) => ({
                        label: key,
                        value: value
                    }));
                }

                setProduct({ ...productData, inStock: productData.stock > 0, specs: specsArray, reviews: 0 });

                // Load reviews
                try {
                    const token = localStorage.getItem("access_token");
                    const headers = token ? { Authorization: `Bearer ${token}` } : {};
                    
                    const reviewsRes = await fetch(`/reviews/?product_id=${productData.id}&limit=100`, {
                        headers
                    });
                    const reviewsData = await reviewsRes.json();
                    const reviewsArray = Array.isArray(reviewsData) ? reviewsData : [];
                    setReviews(reviewsArray);
                    
                    // Инициализируем likedReviews из данных сервера
                    const likedMap = {};
                    reviewsArray.forEach(r => {
                        if (r.user_liked) {
                            likedMap[r.id] = true;
                        }
                    });
                    setLikedReviews(likedMap);
                    
                    // Update product with review count
                    setProduct(prev => ({ ...prev, reviews: reviewsArray.length }));
                } catch (err) {
                    console.error('Error fetching reviews:', err);
                    setReviews([]);
                }

                // Load related products (same category)
                if (productData.category_id) {
                    try {
                        const relatedRes = await fetch(`/products/?category_id=${productData.category_id}&page_size=4`);
                        const relatedData = await relatedRes.json();
                        const items = relatedData.items || relatedData;
                        setRelatedProducts(
                            items
                                .filter(p => p.id !== productData.id)
                                .map(p => ({ ...p, inStock: p.stock > 0 }))
                                .slice(0, 4)
                        );
                    } catch (err) {
                        console.error('Error loading related products:', err);
                    }
                }
            } catch (error) {
                console.error('Error fetching data:', error);
            } finally {
                setLoading(false);
            }
        };

        fetchData();
    }, [productId]);

    const loadCartCount = async () => {
        try {
            const res = await authFetch('/cart/');
            if (res.ok) {
                const data = await res.json();
                setCartCount(data.total_quantity || 0);
            }
        } catch (err) {
            console.error('Error loading cart count:', err);
        }
    };

    useEffect(() => {
        loadCartCount();
    }, []);

    const reloadReviews = async () => {
        if (!product || !product.id) return;
        try {
            const token = localStorage.getItem("access_token");
            const headers = token ? { Authorization: `Bearer ${token}` } : {};
            
            const reviewsRes = await fetch(`/reviews/?product_id=${product.id}&limit=100`, {
                headers
            });
            if (!reviewsRes.ok) return;
            
            const reviewsData = await reviewsRes.json();
            console.log('reloadReviews: raw reviewsData:', JSON.stringify(reviewsData, null, 2));
            const reviewsArray = Array.isArray(reviewsData) ? reviewsData : [];
            console.log('reloadReviews: first review:', reviewsArray[0]);
            console.log('reloadReviews: user_liked field:', reviewsArray[0]?.user_liked);
            setReviews(reviewsArray);
            
            // Обновляем likedReviews
            const likedMap = {};
            reviewsArray.forEach(r => {
                if (r.user_liked) {
                    likedMap[r.id] = true;
                }
            });
            console.log('reloadReviews: likedMap:', likedMap);
            setLikedReviews(likedMap);
        } catch (err) {
            console.error('Error reloading reviews:', err);
        }
    };

    const handleAddToCart = async (quantity = 1, goToCart = false) => {
        const actualQty = quantity ?? qtyRef.current ?? 1;
        if (!isAuthenticated()) {
            window.location.href = '/login';
            return;
        }
        try {
            const response = await authFetch('/cart/items', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    product_id: product.id,
                    quantity: actualQty
                }),
            });

            if (!response.ok) {
                const errorData = await response.json();
                console.error('Error adding to cart:', errorData);
            } else {
                console.log(`Added ${actualQty} item(s) to cart`);
                loadCartCount();
                if (goToCart) {
                    navigate('/cart');
                }
            }
        } catch (err) {
            console.error('Failed to add to cart:', err);
        }
    };

    const handleOpenProduct = (p) => {
        navigate(`/product/${p.id}`);
    };

    const handleHomeClick = () => {
        navigate('/');
    };

    const onOpenProduct = (p) => {
        navigate(`/products/${p.id}`);
    };

    if (loading) return (
        <div className="general-page">
            <Header cartCount={cartCount} />
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', height: '100vh', fontFamily: "'DM Sans', sans-serif" }}>
                Загрузка...
            </div>
        </div>
    );

    if (!product) return (
        <div className="general-page">
            <Header cartCount={cartCount} />
            <main className="general-main">
                <div className="general-container">
                    <h2>Товар не найден</h2>
                    <Link to="/">← На главную</Link>
                </div>
            </main>
            <Footer />
        </div>
    );

    return (
        <div className="general-page">
            <Header cartCount={cartCount} />

            <main className="general-main">
                <div className="general-container">
                    <div className="product-detail product-detail-new">
                        <Breadcrumb product={product} onHomeClick={handleHomeClick} />

                        <div className="product-main-content">
                            <div className="product-grid">
                                <Gallery product={product} />
                                <ProductInfo
                                    product={product}
                                    qtyRef={qtyRef}
                                    onAddToCart={handleAddToCart}
                                    onBuyNow={() => handleAddToCart(null, true)}
                                />
                            </div>

                            <Tabs product={product} reviewList={reviews} likedReviews={likedReviews} onReviewAdded={() => {
                                // Перезагружаем отзывы только после отправки нового отзыва
                                // Для лайков используем onLikeUpdated
                            }} onLikeUpdated={() => {
                                reloadReviews();
                            }} setReviews={setReviews} />

                            {relatedProducts.length > 0 && (
                                <RelatedProducts
                                    products={relatedProducts}
                                    onOpenProduct={onOpenProduct}
                                />
                            )}
                        </div>
                    </div>
                </div>

            </main>

            <footer>
                <div className="general-container">
                    <Brands />

                </div>
                <Footer />
            </footer>
        </div>
    );
}

export default ProductPage;