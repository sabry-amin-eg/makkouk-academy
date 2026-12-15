-- استعلامات تدريبية على قاعدة البيانات الافتراضية
SELECT COUNT(*) AS products_count FROM products;
SELECT sku, product_name_ar, on_hand, reorder_min FROM products WHERE on_hand <= reorder_min ORDER BY on_hand;
SELECT category_ar, ROUND(SUM(on_hand*unit_cost_egp),2) AS stock_value_egp FROM products GROUP BY category_ar ORDER BY stock_value_egp DESC;
SELECT s.supplier_id, s.supplier_name_ar, ROUND(SUM(l.line_total_egp),2) AS purchase_total_egp FROM purchase_orders p JOIN suppliers s ON s.supplier_id=p.supplier_id JOIN purchase_lines l ON l.purchase_order_id=p.purchase_order_id GROUP BY s.supplier_id,s.supplier_name_ar ORDER BY purchase_total_egp DESC;
