// All visible device text is local. Arbitrary serial strings never become labels.
static const char *const faces[] = {"待机",   "开心", "思考",   "工作", "生气", "疑惑",
                                    "震惊",   "疲劳", "睡眠",   "委屈", "得意", "庆祝",
                                    "高负载", "错误", "连接中", "放松"};
static const char *const states[] = {"待机",     "排队等待", "加载模型", "执行任务",
                                     "运行测试", "采样进度", "任务完成", "任务失败"};
static const char *const pages[] = {"宠物", "任务", "负载"};
#define STANDALONE "独立模式"
#define LINKED "已连接"
#define QUEUE_LABEL "队列"
