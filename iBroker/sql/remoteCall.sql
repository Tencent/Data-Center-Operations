/*
 Navicat Premium Data Transfer

 Source Server         : 127.0.0.1
 Source Server Type    : MariaDB
 Source Server Version : 100407
 Source Host           : 127.0.0.1:3306
 Source Schema         : nBroker

 Target Server Type    : MariaDB
 Target Server Version : 100407
 File Encoding         : 65001

 Date: 30/10/2019 14:39:04
*/

SET NAMES utf8mb4;
SET FOREIGN_KEY_CHECKS = 0;

-- ----------------------------
-- Table structure for remoteCall
-- ----------------------------
DROP TABLE IF EXISTS `remoteCall`;
CREATE TABLE `remoteCall`  (
  `id` int(11) NOT NULL AUTO_INCREMENT,
  `correlation_id` varchar(255) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NOT NULL COMMENT 'uuid for single worker task, key for joining fields accross tables. can be null if not allocated',
  `request` mediumtext CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NULL COMMENT 'request params to remote system',
  `header` text CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NULL DEFAULT NULL COMMENT 'call header',
  `is_async` tinyint(1) NULL DEFAULT NULL COMMENT 'if the call is async',
  `result` mediumtext CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NOT NULL COMMENT 'request recevied time',
  `exceptions` text CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NULL DEFAULT NULL COMMENT 'exception raised during proxy handle biz',
  `call_time` int(20) NULL DEFAULT NULL COMMENT 'millseconds elapsed in single worker',
  PRIMARY KEY (`id`) USING BTREE
) ENGINE = InnoDB AUTO_INCREMENT = 1 CHARACTER SET = utf8mb4 COLLATE = utf8mb4_general_ci ROW_FORMAT = Dynamic;

SET FOREIGN_KEY_CHECKS = 1;
