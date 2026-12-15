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

 Date: 29/10/2019 01:45:46
*/

SET NAMES utf8mb4;
SET FOREIGN_KEY_CHECKS = 0;

-- ----------------------------
-- Table structure for proxyRequest
-- ----------------------------
DROP TABLE IF EXISTS `proxyRequest`;
CREATE TABLE `proxyRequest`  (
  `id` int(11) NOT NULL AUTO_INCREMENT,
  `correlation_id` varchar(255) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NOT NULL COMMENT 'uuid for single worker task, key for joining fields accross tables. can be null if not allocated',
  `request` mediumtext CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NULL COMMENT 'request params from client',
  `forward_key` mediumtext CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NULL COMMENT 'forward routing key(if routed)',
  `exceptions` text CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NULL DEFAULT NULL COMMENT 'exception raised during proxy handle biz',
  `request_time` datetime(0) NOT NULL COMMENT 'request recevied time',
  `response_time` datetime(0) NOT NULL COMMENT 'request response time',
  PRIMARY KEY (`id`) USING BTREE
) ENGINE = InnoDB AUTO_INCREMENT = 1 CHARACTER SET = utf8mb4 COLLATE = utf8mb4_general_ci ROW_FORMAT = Dynamic;

SET FOREIGN_KEY_CHECKS = 1;
