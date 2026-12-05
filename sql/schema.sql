-- Структура базы учебного магазина кафедры информационных систем.
-- Сейчас сайт на бесплатном хостинге работает на SQLite, файл db.sqlite3.
-- Набор таблиц тот же, его можно перенести в PostgreSQL.

CREATE TABLE "django_migrations" ("id" integer NOT NULL PRIMARY KEY AUTOINCREMENT, "app" varchar(255) NOT NULL, "name" varchar(255) NOT NULL, "applied" datetime NOT NULL);

CREATE TABLE "django_content_type" ("id" integer NOT NULL PRIMARY KEY AUTOINCREMENT, "app_label" varchar(100) NOT NULL, "model" varchar(100) NOT NULL);

CREATE UNIQUE INDEX "django_content_type_app_label_model_76bd3d3b_uniq" ON "django_content_type" ("app_label", "model");

CREATE TABLE "auth_permission" ("id" integer NOT NULL PRIMARY KEY AUTOINCREMENT, "content_type_id" integer NOT NULL REFERENCES "django_content_type" ("id") DEFERRABLE INITIALLY DEFERRED, "codename" varchar(100) NOT NULL, "name" varchar(255) NOT NULL);

CREATE INDEX "auth_permission_content_type_id_2f476e4b" ON "auth_permission" ("content_type_id");

CREATE UNIQUE INDEX "auth_permission_content_type_id_codename_01ab375a_uniq" ON "auth_permission" ("content_type_id", "codename");

CREATE TABLE "auth_group" ("id" integer NOT NULL PRIMARY KEY AUTOINCREMENT, "name" varchar(150) NOT NULL UNIQUE);

CREATE TABLE "auth_user" ("id" integer NOT NULL PRIMARY KEY AUTOINCREMENT, "password" varchar(128) NOT NULL, "last_login" datetime NULL, "is_superuser" bool NOT NULL, "username" varchar(150) NOT NULL UNIQUE, "last_name" varchar(150) NOT NULL, "email" varchar(254) NOT NULL, "is_staff" bool NOT NULL, "is_active" bool NOT NULL, "date_joined" datetime NOT NULL, "first_name" varchar(150) NOT NULL);

CREATE TABLE "auth_group_permissions" ("id" integer NOT NULL PRIMARY KEY AUTOINCREMENT, "group_id" integer NOT NULL REFERENCES "auth_group" ("id") DEFERRABLE INITIALLY DEFERRED, "permission_id" integer NOT NULL REFERENCES "auth_permission" ("id") DEFERRABLE INITIALLY DEFERRED);

CREATE INDEX "auth_group_permissions_group_id_b120cbf9" ON "auth_group_permissions" ("group_id");

CREATE INDEX "auth_group_permissions_permission_id_84c5c92e" ON "auth_group_permissions" ("permission_id");

CREATE UNIQUE INDEX "auth_group_permissions_group_id_permission_id_0cd325b0_uniq" ON "auth_group_permissions" ("group_id", "permission_id");

CREATE TABLE "auth_user_groups" ("id" integer NOT NULL PRIMARY KEY AUTOINCREMENT, "user_id" integer NOT NULL REFERENCES "auth_user" ("id") DEFERRABLE INITIALLY DEFERRED, "group_id" integer NOT NULL REFERENCES "auth_group" ("id") DEFERRABLE INITIALLY DEFERRED);

CREATE INDEX "auth_user_groups_group_id_97559544" ON "auth_user_groups" ("group_id");

CREATE INDEX "auth_user_groups_user_id_6a12ed8b" ON "auth_user_groups" ("user_id");

CREATE UNIQUE INDEX "auth_user_groups_user_id_group_id_94350c0c_uniq" ON "auth_user_groups" ("user_id", "group_id");

CREATE TABLE "auth_user_user_permissions" ("id" integer NOT NULL PRIMARY KEY AUTOINCREMENT, "user_id" integer NOT NULL REFERENCES "auth_user" ("id") DEFERRABLE INITIALLY DEFERRED, "permission_id" integer NOT NULL REFERENCES "auth_permission" ("id") DEFERRABLE INITIALLY DEFERRED);

CREATE INDEX "auth_user_user_permissions_permission_id_1fbb5f2c" ON "auth_user_user_permissions" ("permission_id");

CREATE INDEX "auth_user_user_permissions_user_id_a95ead1b" ON "auth_user_user_permissions" ("user_id");

CREATE UNIQUE INDEX "auth_user_user_permissions_user_id_permission_id_14a6b632_uniq" ON "auth_user_user_permissions" ("user_id", "permission_id");

CREATE TABLE "django_session" ("session_key" varchar(40) NOT NULL PRIMARY KEY, "session_data" text NOT NULL, "expire_date" datetime NOT NULL);

CREATE INDEX "django_session_expire_date_a5c62663" ON "django_session" ("expire_date");

CREATE TABLE "isms_infoasset" ("id" integer NOT NULL PRIMARY KEY AUTOINCREMENT, "name" varchar(160) NOT NULL, "owner" varchar(120) NOT NULL, "value" varchar(40) NOT NULL, "note" text NOT NULL);

CREATE TABLE "isms_incident" ("id" integer NOT NULL PRIMARY KEY AUTOINCREMENT, "title" varchar(200) NOT NULL, "level" varchar(10) NOT NULL, "state" varchar(10) NOT NULL, "description" text NOT NULL, "source" varchar(80) NOT NULL, "created" datetime NOT NULL, "closed_note" text NOT NULL);

CREATE TABLE "isms_auditevent" ("id" integer NOT NULL PRIMARY KEY AUTOINCREMENT, "username" varchar(150) NOT NULL, "action" varchar(80) NOT NULL, "path" varchar(200) NOT NULL, "ip" varchar(64) NOT NULL, "ok" bool NOT NULL, "detail" text NOT NULL, "created" datetime NOT NULL, "user_id" integer NULL REFERENCES "auth_user" ("id") DEFERRABLE INITIALLY DEFERRED);

CREATE INDEX "isms_auditevent_user_id_446ded93" ON "isms_auditevent" ("user_id");

CREATE TABLE "isms_riskitem" ("id" integer NOT NULL PRIMARY KEY AUTOINCREMENT, "threat" varchar(200) NOT NULL, "likelihood" smallint unsigned NOT NULL CHECK ("likelihood" >= 0), "impact" smallint unsigned NOT NULL CHECK ("impact" >= 0), "treatment" varchar(20) NOT NULL, "control" text NOT NULL, "asset_id" bigint NOT NULL REFERENCES "isms_infoasset" ("id") DEFERRABLE INITIALLY DEFERRED);

CREATE INDEX "isms_riskitem_asset_id_2583688b" ON "isms_riskitem" ("asset_id");

CREATE TABLE "shop_category" ("id" integer NOT NULL PRIMARY KEY AUTOINCREMENT, "name" varchar(120) NOT NULL, "slug" varchar(50) NOT NULL UNIQUE, "description" text NOT NULL, "sort" integer unsigned NOT NULL CHECK ("sort" >= 0), "image" varchar(100) NULL);

CREATE TABLE "shop_product" ("id" integer NOT NULL PRIMARY KEY AUTOINCREMENT, "name" varchar(200) NOT NULL, "slug" varchar(50) NOT NULL UNIQUE, "brand" varchar(80) NOT NULL, "volume" varchar(40) NOT NULL, "price" decimal NOT NULL, "old_price" decimal NULL, "description" text NOT NULL, "in_stock" bool NOT NULL, "created" datetime NOT NULL, "category_id" bigint NOT NULL REFERENCES "shop_category" ("id") DEFERRABLE INITIALLY DEFERRED);

CREATE INDEX "shop_product_category_id_14d7eea8" ON "shop_product" ("category_id");

CREATE TABLE "shop_productimage" ("id" integer NOT NULL PRIMARY KEY AUTOINCREMENT, "image" varchar(100) NULL, "caption" varchar(120) NOT NULL, "product_id" bigint NOT NULL REFERENCES "shop_product" ("id") DEFERRABLE INITIALLY DEFERRED);

CREATE INDEX "shop_productimage_product_id_65b3b20c" ON "shop_productimage" ("product_id");

CREATE TABLE "shop_productvolume" ("id" integer NOT NULL PRIMARY KEY AUTOINCREMENT, "label" varchar(40) NOT NULL, "price" decimal NOT NULL, "old_price" decimal NULL, "in_stock" bool NOT NULL, "sort" smallint unsigned NOT NULL CHECK ("sort" >= 0), "product_id" bigint NOT NULL REFERENCES "shop_product" ("id") DEFERRABLE INITIALLY DEFERRED);

CREATE INDEX "shop_productvolume_product_id_5d471763" ON "shop_productvolume" ("product_id");

CREATE TABLE "shop_article" ("id" integer NOT NULL PRIMARY KEY AUTOINCREMENT, "title" varchar(200) NOT NULL, "slug" varchar(50) NOT NULL UNIQUE, "tag" varchar(40) NOT NULL, "body" text NOT NULL, "published" date NOT NULL);

CREATE TABLE "shop_contactrequest" ("id" integer NOT NULL PRIMARY KEY AUTOINCREMENT, "name" varchar(80) NOT NULL, "email" varchar(254) NOT NULL, "phone" varchar(30) NOT NULL, "text" text NOT NULL, "attachment" varchar(100) NULL, "created" datetime NOT NULL, "handled" bool NOT NULL);

CREATE TABLE "shop_buyeraddress" ("id" integer NOT NULL PRIMARY KEY AUTOINCREMENT, "title" varchar(40) NOT NULL, "line" varchar(250) NOT NULL, "user_id" integer NOT NULL REFERENCES "auth_user" ("id") DEFERRABLE INITIALLY DEFERRED);

CREATE INDEX "shop_buyeraddress_user_id_36376a49" ON "shop_buyeraddress" ("user_id");

CREATE TABLE "shop_order" ("id" integer NOT NULL PRIMARY KEY AUTOINCREMENT, "number" varchar(20) NOT NULL UNIQUE, "status" varchar(20) NOT NULL, "phone" varchar(30) NOT NULL, "address" varchar(250) NOT NULL, "comment" text NOT NULL, "total" decimal NOT NULL, "created" datetime NOT NULL, "buyer_name" varchar(80) NOT NULL, "user_id" integer NULL REFERENCES "auth_user" ("id") DEFERRABLE INITIALLY DEFERRED);

CREATE INDEX "shop_order_user_id_00aba627" ON "shop_order" ("user_id");

CREATE TABLE "shop_orderline" ("id" integer NOT NULL PRIMARY KEY AUTOINCREMENT, "title" varchar(200) NOT NULL, "price" decimal NOT NULL, "qty" integer unsigned NOT NULL CHECK ("qty" >= 0), "order_id" bigint NOT NULL REFERENCES "shop_order" ("id") DEFERRABLE INITIALLY DEFERRED, "product_id" bigint NOT NULL REFERENCES "shop_product" ("id") DEFERRABLE INITIALLY DEFERRED);

CREATE INDEX "shop_orderline_order_id_8ad562c5" ON "shop_orderline" ("order_id");

CREATE INDEX "shop_orderline_product_id_3f3985f6" ON "shop_orderline" ("product_id");

CREATE TABLE "shop_cartitem" ("id" integer NOT NULL PRIMARY KEY AUTOINCREMENT, "qty" integer unsigned NOT NULL CHECK ("qty" >= 0), "user_id" integer NOT NULL REFERENCES "auth_user" ("id") DEFERRABLE INITIALLY DEFERRED, "product_id" bigint NOT NULL REFERENCES "shop_product" ("id") DEFERRABLE INITIALLY DEFERRED, "volume_id" bigint NULL REFERENCES "shop_productvolume" ("id") DEFERRABLE INITIALLY DEFERRED);

CREATE INDEX "shop_cartitem_product_id_09e4b7dd" ON "shop_cartitem" ("product_id");

CREATE INDEX "shop_cartitem_user_id_5a7eba01" ON "shop_cartitem" ("user_id");

CREATE INDEX "shop_cartitem_volume_id_bcb65881" ON "shop_cartitem" ("volume_id");

CREATE UNIQUE INDEX "shop_cartitem_user_id_product_id_volume_id_57b09c7c_uniq" ON "shop_cartitem" ("user_id", "product_id", "volume_id");

CREATE TABLE "shop_review" ("id" integer NOT NULL PRIMARY KEY AUTOINCREMENT, "author_name" varchar(80) NOT NULL, "text" text NOT NULL, "rating" smallint unsigned NOT NULL CHECK ("rating" >= 0), "created" datetime NOT NULL, "published" bool NOT NULL, "product_id" bigint NULL REFERENCES "shop_product" ("id") DEFERRABLE INITIALLY DEFERRED, "user_id" integer NOT NULL REFERENCES "auth_user" ("id") DEFERRABLE INITIALLY DEFERRED);

CREATE INDEX "shop_review_product_id_f74dddfd" ON "shop_review" ("product_id");

CREATE INDEX "shop_review_user_id_02dce754" ON "shop_review" ("user_id");

CREATE TABLE "shop_profile" ("id" integer NOT NULL PRIMARY KEY AUTOINCREMENT, "role" varchar(20) NOT NULL, "phone" varchar(30) NOT NULL, "city" varchar(80) NOT NULL, "user_id" integer NOT NULL UNIQUE REFERENCES "auth_user" ("id") DEFERRABLE INITIALLY DEFERRED, "changed" datetime NOT NULL);

CREATE TABLE "shop_subscribe" ("id" integer NOT NULL PRIMARY KEY AUTOINCREMENT, "email" varchar(254) NOT NULL UNIQUE, "created" datetime NOT NULL);

CREATE TABLE "shop_storefront" ("id" integer NOT NULL PRIMARY KEY AUTOINCREMENT, "title" varchar(200) NOT NULL, "lead" text NOT NULL, "banner" varchar(100) NULL);

CREATE TABLE "shop_maintenancewindow" ("id" integer NOT NULL PRIMARY KEY AUTOINCREMENT, "starts" datetime NOT NULL, "ends" datetime NOT NULL, "note" varchar(200) NOT NULL);
