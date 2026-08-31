from django.db import models


class ProductSPU(models.Model):
    """商品实体（SPU），与 Gallery spu_id / sku_ids.json 对齐。"""

    spu_id = models.CharField(
        verbose_name='SPU外部ID', max_length=100, unique=True, db_index=True,
    )
    title = models.CharField(verbose_name='商品名称', max_length=1000, blank=True, default='')
    description = models.TextField(verbose_name='商品描述', blank=True, default='')
    category_l1 = models.CharField(
        verbose_name='一级类目', max_length=128, blank=True, default='',
    )
    category_l2 = models.CharField(
        verbose_name='二级类目', max_length=128, blank=True, default='',
    )
    category_l3 = models.CharField(
        verbose_name='三级类目', max_length=500, blank=True, default='',
    )
    brand = models.CharField(verbose_name='品牌', max_length=200, blank=True, default='')
    is_secondhand = models.BooleanField(verbose_name='是否二手', default=False)
    image_url = models.CharField(
        verbose_name='主图URL', max_length=1000, blank=True, default='',
    )
    image_urls = models.JSONField(default=list, blank=True, verbose_name='图集URL')
    title_ch = models.CharField(
        verbose_name='商品名称(中文)', max_length=1000, blank=True, default='',
    )
    description_ch = models.TextField(
        verbose_name='商品描述(中文)', blank=True, default='',
    )
    category_l1_ch = models.CharField(
        verbose_name='一级类目(中文)', max_length=128, blank=True, default='',
    )
    category_l2_ch = models.CharField(
        verbose_name='二级类目(中文)', max_length=128, blank=True, default='',
    )
    category_l3_ch = models.CharField(
        verbose_name='三级类目(中文)', max_length=500, blank=True, default='',
    )

    def __str__(self):
        return self.title or self.spu_id

    class Meta:
        ordering = ['-id']
        verbose_name = '商品SPU'
        verbose_name_plural = verbose_name


class ProductSKU(models.Model):
    """报价实体（SKU / offer），同一 SPU 下多店铺多价格。"""

    spu = models.ForeignKey(
        ProductSPU,
        on_delete=models.CASCADE,
        related_name='skus',
        verbose_name='所属SPU',
    )
    shop_name = models.CharField(
        verbose_name='店铺名称', max_length=100, blank=True, default='',
    )
    price = models.FloatField(verbose_name='价格', default=0.0)
    original_price = models.FloatField(
        verbose_name='原价', null=True, blank=True,
    )
    history_low_price = models.FloatField(
        verbose_name='历史最低价', null=True, blank=True,
    )
    comment_count = models.IntegerField(verbose_name='所有评论', default=0)
    good_comment_count = models.IntegerField(verbose_name='好评', default=0)
    general_comment_count = models.IntegerField(verbose_name='中评', default=0)
    poor_comment_count = models.IntegerField(verbose_name='差评', default=0)
    goods_url = models.CharField(
        verbose_name='商品链接', max_length=1000, blank=True, default='',
    )
    platform = models.CharField(
        verbose_name='平台', max_length=32, blank=True, default='shopify',
    )
    is_synthetic = models.BooleanField(verbose_name='是否合成报价', default=False)

    def __str__(self):
        spu_ext = self.spu.spu_id if self.spu_id else ''
        return f'{spu_ext}:{self.shop_name}'

    class Meta:
        ordering = ['price', 'id']
        verbose_name = '商品SKU'
        verbose_name_plural = verbose_name


class RecognitionTask(models.Model):
    STATUS_UPLOADED = 'uploaded'
    STATUS_RECOGNIZING = 'recognizing'
    STATUS_READY = 'ready'
    STATUS_FAILED = 'failed'

    task_id = models.CharField(max_length=64, unique=True, db_index=True, verbose_name='任务ID')
    image = models.ImageField(upload_to='tasks/', null=True, blank=True, verbose_name='上传图片')
    attributes = models.JSONField(default=dict, blank=True, verbose_name='识别属性')
    search_key = models.CharField(max_length=300, blank=True, default='', verbose_name='搜索关键词')
    status = models.CharField(
        max_length=32, blank=True, default=STATUS_UPLOADED, verbose_name='任务状态',
    )
    version = models.PositiveIntegerField(default=1, verbose_name='版本号')
    query_item_json = models.JSONField(default=dict, blank=True, verbose_name='标准商品表示')
    query_supplement_json = models.JSONField(
        default=dict, blank=True, verbose_name='NL 补充查询（不覆盖识图 JSON）',
    )
    nl_session_json = models.JSONField(
        default=dict, blank=True, verbose_name='NL 会话（标签/偏好累积）',
    )
    result_snapshot_json = models.JSONField(default=dict, blank=True, verbose_name='聚合结果快照')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')

    class Meta:
        ordering = ['-created_at']
        verbose_name = '识别任务'
        verbose_name_plural = verbose_name

    def __str__(self):
        return self.task_id


class MyFollow(models.Model):
    SCOPE_SPU = 'spu'
    SCOPE_SKU = 'sku'
    SCOPE_SHOP = 'shop'
    SCOPE_CHOICES = [
        (SCOPE_SPU, 'SPU级'),
        (SCOPE_SKU, 'SKU级'),
        (SCOPE_SHOP, '店铺级'),
    ]
    SKU_SENTINEL = 0

    device_id = models.CharField(max_length=128, db_index=True, verbose_name='设备ID')
    user_id = models.CharField(
        max_length=128, blank=True, default='', db_index=True, verbose_name='用户ID',
    )
    spu_id = models.CharField(max_length=100, db_index=True, verbose_name='SPU ID')
    sku_id = models.IntegerField(default=0, verbose_name='SKU主键')
    scope = models.CharField(
        max_length=16, choices=SCOPE_CHOICES, default=SCOPE_SPU, verbose_name='关注范围',
    )
    shop_name = models.CharField(
        max_length=100, blank=True, default='', verbose_name='店铺名',
    )
    platform = models.CharField(
        max_length=32, blank=True, default='', verbose_name='平台',
    )
    product_id = models.CharField(
        max_length=64, blank=True, default='', db_index=True, verbose_name='商品ID快照',
    )
    task_id = models.CharField(max_length=64, blank=True, default='', verbose_name='任务ID')
    title = models.CharField(max_length=500, blank=True, default='', verbose_name='标题快照')
    target_price = models.FloatField(null=True, blank=True, verbose_name='目标价')
    anchor_price = models.FloatField(default=0, verbose_name='订阅锚定价格')
    is_active = models.BooleanField(default=True, verbose_name='是否有效')
    alert_notified_at = models.DateTimeField(
        null=True, blank=True, verbose_name='上次降价提醒时间',
    )
    alert_notified_target = models.FloatField(
        null=True, blank=True, verbose_name='已提醒时的目标价',
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')

    class Meta:
        ordering = ['-created_at']
        verbose_name = '降价关注'
        verbose_name_plural = verbose_name
        constraints = [
            models.UniqueConstraint(
                fields=[
                    'device_id', 'spu_id', 'scope', 'sku_id', 'shop_name', 'platform',
                ],
                name='unique_follow_scope',
            ),
        ]
        indexes = [
            models.Index(
                fields=['device_id', 'is_active', '-created_at'],
                name='follow_dev_active_created',
            ),
            models.Index(
                fields=['spu_id', 'scope', 'is_active'],
                name='follow_spu_scope_active',
            ),
        ]

    def __str__(self):
        return f'{self.device_id}:{self.spu_id}:{self.scope}'


class PriceSnapshot(models.Model):
    product_id = models.CharField(max_length=64, db_index=True, verbose_name='商品ID')
    recorded_at = models.DateField(db_index=True, verbose_name='记录日期')
    price = models.FloatField(verbose_name='价格')
    source = models.CharField(
        max_length=32, default='manual', verbose_name='来源',
    )

    class Meta:
        ordering = ['-recorded_at']
        verbose_name = '价格快照'
        verbose_name_plural = verbose_name
        unique_together = [('product_id', 'recorded_at')]

    def __str__(self):
        return f'{self.product_id}@{self.recorded_at}'


class PurchasePlanCache(models.Model):
    product_id = models.CharField(
        max_length=64, db_index=True, verbose_name='商品ID',
    )
    device_id = models.CharField(
        max_length=128, default='guest', db_index=True, verbose_name='设备ID',
    )
    plans_json = models.JSONField(default=list, blank=True, verbose_name='方案JSON(废弃)')
    decision_json = models.JSONField(default=dict, blank=True, verbose_name='购买决策JSON')
    source = models.CharField(
        max_length=16, default='rule', verbose_name='来源',
    )
    generated_at = models.DateTimeField(auto_now=True, verbose_name='生成时间')

    class Meta:
        verbose_name = '购买方案缓存'
        verbose_name_plural = verbose_name
        constraints = [
            models.UniqueConstraint(
                fields=['product_id', 'device_id'],
                name='unique_purchase_plan_per_device',
            ),
        ]

    def __str__(self):
        return f'{self.product_id}:{self.device_id}'


class PromotionBase(models.Model):
    """平台优惠活动抽象基类（各平台独立表）。"""

    STATUS_ACTIVE = 'active'
    STATUS_EXPIRED = 'expired'
    STATUS_UPCOMING = 'upcoming'
    STATUS_CHOICES = [
        (STATUS_ACTIVE, '生效中'),
        (STATUS_EXPIRED, '已过期'),
        (STATUS_UPCOMING, '未开始'),
    ]

    spu_id = models.CharField(max_length=100, db_index=True, verbose_name='SPU ID')
    sku_id = models.IntegerField(null=True, blank=True, verbose_name='SKU主键')
    platform_key = models.CharField(max_length=32, db_index=True, verbose_name='平台')
    promotion_type = models.CharField(max_length=32, verbose_name='优惠类型')
    title = models.CharField(max_length=200, verbose_name='标题')
    raw_text = models.TextField(blank=True, default='', verbose_name='原始文案')
    discount_amount = models.FloatField(default=0.0, verbose_name='优惠面额')
    threshold_amount = models.FloatField(null=True, blank=True, verbose_name='满减门槛')
    start_at = models.DateTimeField(verbose_name='开始时间')
    end_at = models.DateTimeField(verbose_name='结束时间')
    is_claim_required = models.BooleanField(default=False, verbose_name='需先领券')
    is_member_only = models.BooleanField(default=False, verbose_name='会员专享')
    is_new_user_only = models.BooleanField(default=False, verbose_name='新人专享')
    is_stackable = models.BooleanField(default=False, verbose_name='可叠加')
    status = models.CharField(
        max_length=16, choices=STATUS_CHOICES, default=STATUS_ACTIVE, verbose_name='状态',
    )
    extra_json = models.JSONField(default=dict, blank=True, verbose_name='平台扩展')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')

    class Meta:
        abstract = True
        ordering = ['-discount_amount', 'id']


class JdPromotion(PromotionBase):
    class Meta:
        db_table = 'jd_promotions'
        verbose_name = '京东优惠'
        verbose_name_plural = verbose_name


class TaobaoPromotion(PromotionBase):
    class Meta:
        db_table = 'taobao_promotions'
        verbose_name = '淘宝优惠'
        verbose_name_plural = verbose_name


class TmallPromotion(PromotionBase):
    class Meta:
        db_table = 'tmall_promotions'
        verbose_name = '天猫优惠'
        verbose_name_plural = verbose_name


class PddPromotion(PromotionBase):
    class Meta:
        db_table = 'pdd_promotions'
        verbose_name = '拼多多优惠'
        verbose_name_plural = verbose_name


class ShopifyPromotion(PromotionBase):
    class Meta:
        db_table = 'shopify_promotions'
        verbose_name = 'Shopify优惠'
        verbose_name_plural = verbose_name


PLATFORM_PROMOTION_MODELS = {
    'jd': JdPromotion,
    'taobao': TaobaoPromotion,
    'tmall': TmallPromotion,
    'pdd': PddPromotion,
    'shopify': ShopifyPromotion,
}

PLATFORM_PROMOTION_TABLES = {
    'jd': 'jd_promotions',
    'taobao': 'taobao_promotions',
    'tmall': 'tmall_promotions',
    'pdd': 'pdd_promotions',
    'shopify': 'shopify_promotions',
}


class UserPromotionState(models.Model):
    device_id = models.CharField(max_length=128, db_index=True, verbose_name='设备ID')
    user_id = models.CharField(
        max_length=128, blank=True, default='', db_index=True, verbose_name='用户ID',
    )
    platform_key = models.CharField(max_length=32, db_index=True, verbose_name='平台')
    promotion_id = models.IntegerField(verbose_name='优惠ID')
    promotion_model = models.CharField(max_length=64, verbose_name='优惠表')
    claimed = models.BooleanField(default=False, verbose_name='已领取')
    used = models.BooleanField(default=False, verbose_name='已使用')
    used_at = models.DateTimeField(null=True, blank=True, verbose_name='使用时间')
    eligible = models.BooleanField(default=True, verbose_name='满足资格')
    opted_out = models.BooleanField(default=False, verbose_name='用户取消使用')
    ineligible_reason = models.CharField(
        max_length=500, blank=True, default='', verbose_name='不可用原因',
    )
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')

    class Meta:
        verbose_name = '用户优惠状态'
        verbose_name_plural = verbose_name
        constraints = [
            models.UniqueConstraint(
                fields=['device_id', 'platform_key', 'promotion_model', 'promotion_id'],
                name='unique_user_promotion_state',
            ),
        ]

    def __str__(self):
        return f'{self.device_id}:{self.promotion_model}:{self.promotion_id}'
