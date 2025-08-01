"""
Comprehensive WooCommerce data models with Pydantic validation.
All WooCommerce entities properly typed for error-free integration.
"""

from typing import List, Optional, Dict, Any, Union
from datetime import datetime
from decimal import Decimal
from enum import Enum
from pydantic import BaseModel, Field, validator, root_validator

# WooCommerce Order Status Enum
class WooCommerceOrderStatus(str, Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    ON_HOLD = "on-hold"
    COMPLETED = "completed"
    CANCELLED = "cancelled"
    REFUNDED = "refunded"
    FAILED = "failed"
    TRASH = "trash"

# WooCommerce Product Status Enum
class WooCommerceProductStatus(str, Enum):
    DRAFT = "draft"
    PENDING = "pending"
    PRIVATE = "private"
    PUBLISH = "publish"

# WooCommerce Product Type Enum
class WooCommerceProductType(str, Enum):
    SIMPLE = "simple"
    GROUPED = "grouped"
    EXTERNAL = "external"
    VARIABLE = "variable"

# WooCommerce Tax Status Enum
class WooCommerceTaxStatus(str, Enum):
    TAXABLE = "taxable"
    SHIPPING = "shipping"
    NONE = "none"

# WooCommerce Stock Status Enum
class WooCommerceStockStatus(str, Enum):
    IN_STOCK = "instock"
    OUT_OF_STOCK = "outofstock"
    ON_BACKORDER = "onbackorder"

# WooCommerce Backorder Status Enum
class WooCommerceBackorderStatus(str, Enum):
    NO = "no"
    NOTIFY = "notify"
    YES = "yes"

# Base WooCommerce Model
class WooCommerceBaseModel(BaseModel):
    """Base model for all WooCommerce entities."""
    id: int
    date_created: Optional[datetime] = None
    date_created_gmt: Optional[datetime] = None
    date_modified: Optional[datetime] = None
    date_modified_gmt: Optional[datetime] = None

    class Config:
        use_enum_values = True
        json_encoders = {
            datetime: lambda v: v.isoformat() if v else None,
            Decimal: lambda v: float(v) if v else None
        }

# WooCommerce Meta Data
class WooCommerceMetaData(BaseModel):
    """WooCommerce meta data structure."""
    id: int
    key: str
    value: Union[str, int, float, bool, Dict[str, Any]]

# WooCommerce Address
class WooCommerceAddress(BaseModel):
    """WooCommerce billing/shipping address."""
    first_name: str = ""
    last_name: str = ""
    company: str = ""
    address_1: str = ""
    address_2: str = ""
    city: str = ""
    state: str = ""
    postcode: str = ""
    country: str = ""
    email: Optional[str] = None
    phone: Optional[str] = None

# WooCommerce Tax Line
class WooCommerceTaxLine(BaseModel):
    """WooCommerce tax line item."""
    id: int
    rate_code: str
    rate_id: int
    label: str
    compound: bool
    tax_total: str
    shipping_tax_total: str
    rate_percent: float
    meta_data: List[WooCommerceMetaData] = []

# WooCommerce Shipping Line
class WooCommerceShippingLine(BaseModel):
    """WooCommerce shipping line item."""
    id: int
    method_title: str
    method_id: str
    instance_id: str
    total: str
    total_tax: str
    taxes: List[Dict[str, Any]] = []
    meta_data: List[WooCommerceMetaData] = []

# WooCommerce Fee Line
class WooCommerceFeeLine(BaseModel):
    """WooCommerce fee line item."""
    id: int
    name: str
    tax_class: str
    tax_status: WooCommerceTaxStatus
    total: str
    total_tax: str
    taxes: List[Dict[str, Any]] = []
    meta_data: List[WooCommerceMetaData] = []

# WooCommerce Coupon Line
class WooCommerceCouponLine(BaseModel):
    """WooCommerce coupon line item."""
    id: int
    code: str
    discount: str
    discount_tax: str
    meta_data: List[WooCommerceMetaData] = []

# WooCommerce Line Item
class WooCommerceLineItem(BaseModel):
    """WooCommerce order line item."""
    id: int
    name: str
    product_id: int
    variation_id: int = 0
    quantity: int
    tax_class: str = ""
    subtotal: str
    subtotal_tax: str
    total: str
    total_tax: str
    taxes: List[Dict[str, Any]] = []
    meta_data: List[WooCommerceMetaData] = []
    sku: Optional[str] = None
    price: Optional[float] = None
    image: Optional[Dict[str, Any]] = None
    parent_name: Optional[str] = None

# WooCommerce Refund
class WooCommerceRefund(BaseModel):
    """WooCommerce refund data."""
    id: int
    date_created: datetime
    date_created_gmt: datetime
    amount: str
    reason: str
    refunded_by: int
    refunded_payment: bool = False
    meta_data: List[WooCommerceMetaData] = []
    line_items: List[WooCommerceLineItem] = []

# WooCommerce Order
class WooCommerceOrder(WooCommerceBaseModel):
    """Complete WooCommerce Order model with all fields."""
    parent_id: int = 0
    status: WooCommerceOrderStatus
    currency: str
    version: str = ""
    prices_include_tax: bool = False
    date_paid: Optional[datetime] = None
    date_paid_gmt: Optional[datetime] = None
    date_completed: Optional[datetime] = None
    date_completed_gmt: Optional[datetime] = None
    cart_hash: str = ""
    number: str = ""
    meta_data: List[WooCommerceMetaData] = []
    
    # Customer information
    customer_id: int = 0
    customer_ip_address: str = ""
    customer_user_agent: str = ""
    customer_note: str = ""
    
    # Addresses
    billing: WooCommerceAddress
    shipping: WooCommerceAddress
    
    # Payment information
    payment_method: str = ""
    payment_method_title: str = ""
    transaction_id: str = ""
    
    # Totals
    discount_total: str = "0.00"
    discount_tax: str = "0.00"
    shipping_total: str = "0.00"
    shipping_tax: str = "0.00"
    cart_tax: str = "0.00"
    total: str = "0.00"
    total_tax: str = "0.00"
    
    # Line items
    line_items: List[WooCommerceLineItem] = []
    tax_lines: List[WooCommerceTaxLine] = []
    shipping_lines: List[WooCommerceShippingLine] = []
    fee_lines: List[WooCommerceFeeLine] = []
    coupon_lines: List[WooCommerceCouponLine] = []
    refunds: List[WooCommerceRefund] = []
    
    # Additional fields
    set_paid: bool = False
    order_key: str = ""
    
    @validator('total', 'discount_total', 'shipping_total', 'cart_tax', 'total_tax', pre=True)
    def validate_monetary_fields(cls, v):
        """Ensure monetary fields are properly formatted."""
        if isinstance(v, (int, float)):
            return f"{v:.2f}"
        return str(v) if v else "0.00"

# WooCommerce Product Dimension
class WooCommerceProductDimensions(BaseModel):
    """WooCommerce product dimensions."""
    length: str = ""
    width: str = ""
    height: str = ""

# WooCommerce Product Category
class WooCommerceProductCategory(BaseModel):
    """WooCommerce product category."""
    id: int
    name: str
    slug: str

# WooCommerce Product Tag
class WooCommerceProductTag(BaseModel):
    """WooCommerce product tag."""
    id: int
    name: str
    slug: str

# WooCommerce Product Image
class WooCommerceProductImage(BaseModel):
    """WooCommerce product image."""
    id: int
    date_created: datetime
    date_created_gmt: datetime
    date_modified: datetime
    date_modified_gmt: datetime
    src: str
    name: str
    alt: str = ""

# WooCommerce Product Attribute
class WooCommerceProductAttribute(BaseModel):
    """WooCommerce product attribute."""
    id: int
    name: str
    position: int
    visible: bool
    variation: bool
    options: List[str]

# WooCommerce Product Default Attribute
class WooCommerceProductDefaultAttribute(BaseModel):
    """WooCommerce product default attribute."""
    id: int
    name: str
    option: str

# WooCommerce Product Variation
class WooCommerceProductVariation(BaseModel):
    """WooCommerce product variation."""
    id: int
    date_created: datetime
    date_created_gmt: datetime
    date_modified: datetime
    date_modified_gmt: datetime
    description: str = ""
    permalink: str
    sku: str = ""
    price: str = ""
    regular_price: str = ""
    sale_price: str = ""
    date_on_sale_from: Optional[datetime] = None
    date_on_sale_from_gmt: Optional[datetime] = None
    date_on_sale_to: Optional[datetime] = None
    date_on_sale_to_gmt: Optional[datetime] = None
    on_sale: bool = False
    status: WooCommerceProductStatus = WooCommerceProductStatus.PUBLISH
    purchasable: bool = True
    virtual: bool = False
    downloadable: bool = False
    downloads: List[Dict[str, Any]] = []
    download_limit: int = -1
    download_expiry: int = -1
    tax_status: WooCommerceTaxStatus = WooCommerceTaxStatus.TAXABLE
    tax_class: str = ""
    manage_stock: bool = False
    stock_quantity: Optional[int] = None
    stock_status: WooCommerceStockStatus = WooCommerceStockStatus.IN_STOCK
    backorders: WooCommerceBackorderStatus = WooCommerceBackorderStatus.NO
    backorders_allowed: bool = False
    backordered: bool = False
    weight: str = ""
    dimensions: WooCommerceProductDimensions = WooCommerceProductDimensions()
    shipping_class: str = ""
    shipping_class_id: int = 0
    image: Optional[WooCommerceProductImage] = None
    attributes: List[WooCommerceProductAttribute] = []
    menu_order: int = 0
    meta_data: List[WooCommerceMetaData] = []

# WooCommerce Product
class WooCommerceProduct(WooCommerceBaseModel):
    """Complete WooCommerce Product model with all fields."""
    name: str
    slug: str
    permalink: str
    type: WooCommerceProductType = WooCommerceProductType.SIMPLE
    status: WooCommerceProductStatus = WooCommerceProductStatus.PUBLISH
    featured: bool = False
    catalog_visibility: str = "visible"
    description: str = ""
    short_description: str = ""
    sku: str = ""
    price: str = ""
    regular_price: str = ""
    sale_price: str = ""
    date_on_sale_from: Optional[datetime] = None
    date_on_sale_from_gmt: Optional[datetime] = None
    date_on_sale_to: Optional[datetime] = None
    date_on_sale_to_gmt: Optional[datetime] = None
    on_sale: bool = False
    purchasable: bool = True
    total_sales: int = 0
    virtual: bool = False
    downloadable: bool = False
    downloads: List[Dict[str, Any]] = []
    download_limit: int = -1
    download_expiry: int = -1
    external_url: str = ""
    button_text: str = ""
    tax_status: WooCommerceTaxStatus = WooCommerceTaxStatus.TAXABLE
    tax_class: str = ""
    manage_stock: bool = False
    stock_quantity: Optional[int] = None
    stock_status: WooCommerceStockStatus = WooCommerceStockStatus.IN_STOCK
    backorders: WooCommerceBackorderStatus = WooCommerceBackorderStatus.NO
    backorders_allowed: bool = False
    backordered: bool = False
    low_stock_amount: Optional[int] = None
    sold_individually: bool = False
    weight: str = ""
    dimensions: WooCommerceProductDimensions = WooCommerceProductDimensions()
    shipping_required: bool = True
    shipping_taxable: bool = True
    shipping_class: str = ""
    shipping_class_id: int = 0
    reviews_allowed: bool = True
    average_rating: str = "0.00"
    rating_count: int = 0
    upsell_ids: List[int] = []
    cross_sell_ids: List[int] = []
    parent_id: int = 0
    purchase_note: str = ""
    categories: List[WooCommerceProductCategory] = []
    tags: List[WooCommerceProductTag] = []
    images: List[WooCommerceProductImage] = []
    attributes: List[WooCommerceProductAttribute] = []
    default_attributes: List[WooCommerceProductDefaultAttribute] = []
    variations: List[int] = []
    grouped_products: List[int] = []
    menu_order: int = 0
    price_html: str = ""
    related_ids: List[int] = []
    meta_data: List[WooCommerceMetaData] = []
    stock_status_text: str = ""

# WooCommerce Customer
class WooCommerceCustomer(WooCommerceBaseModel):
    """Complete WooCommerce Customer model with all fields."""
    email: str
    first_name: str = ""
    last_name: str = ""
    role: str = "customer"
    username: str = ""
    password: Optional[str] = None
    billing: WooCommerceAddress = WooCommerceAddress()
    shipping: WooCommerceAddress = WooCommerceAddress()
    is_paying_customer: bool = False
    avatar_url: str = ""
    meta_data: List[WooCommerceMetaData] = []

# WooCommerce Coupon
class WooCommerceCoupon(WooCommerceBaseModel):
    """Complete WooCommerce Coupon model with all fields."""
    code: str
    amount: str = "0.00"
    date_expires: Optional[datetime] = None
    date_expires_gmt: Optional[datetime] = None
    discount_type: str = "fixed_cart"
    description: str = ""
    usage_count: int = 0
    individual_use: bool = False
    product_ids: List[int] = []
    excluded_product_ids: List[int] = []
    usage_limit: Optional[int] = None
    usage_limit_per_user: Optional[int] = None
    limit_usage_to_x_items: Optional[int] = None
    free_shipping: bool = False
    product_categories: List[int] = []
    excluded_product_categories: List[int] = []
    exclude_sale_items: bool = False
    minimum_amount: str = "0.00"
    maximum_amount: str = "0.00"
    email_restrictions: List[str] = []
    used_by: List[str] = []
    meta_data: List[WooCommerceMetaData] = []

# WooCommerce Webhook Payload Models
class WooCommerceWebhookPayload(BaseModel):
    """Base webhook payload model."""
    id: int
    action: str
    arg: Union[WooCommerceOrder, WooCommerceProduct, WooCommerceCustomer, WooCommerceCoupon]

class WooCommerceOrderWebhook(WooCommerceWebhookPayload):
    """Order webhook payload."""
    arg: WooCommerceOrder

class WooCommerceProductWebhook(WooCommerceWebhookPayload):
    """Product webhook payload."""
    arg: WooCommerceProduct

class WooCommerceCustomerWebhook(WooCommerceWebhookPayload):
    """Customer webhook payload."""
    arg: WooCommerceCustomer

# API Response Models
class WooCommerceAPIResponse(BaseModel):
    """Generic WooCommerce API response."""
    success: bool
    data: Optional[Union[Dict[str, Any], List[Dict[str, Any]]]] = None
    error: Optional[str] = None
    error_code: Optional[str] = None

class WooCommerceOrderResponse(WooCommerceAPIResponse):
    """WooCommerce order API response."""
    data: Optional[Union[WooCommerceOrder, List[WooCommerceOrder]]] = None

class WooCommerceProductResponse(WooCommerceAPIResponse):
    """WooCommerce product API response."""
    data: Optional[Union[WooCommerceProduct, List[WooCommerceProduct]]] = None

class WooCommerceCustomerResponse(WooCommerceAPIResponse):
    """WooCommerce customer API response."""
    data: Optional[Union[WooCommerceCustomer, List[WooCommerceCustomer]]] = None