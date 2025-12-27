"""# NOTE: не актуален, поскольку замена SendResult на PayloadResult и уже всё сгруппировано по channel_id и post_id в рамках ProcessedPost

#from domain.entities.sendresult import SendResult
from domain.entities.enum_source import ChannelResultStatus
from domain.entities.processedpost import PayloadResult

from collections import defaultdict
from typing import Optional, Dict, List
from datetime import datetime

class StatusAggregator:
    @staticmethod
    def aggregate_results(post_id: str, channel_id: str, payload_index: int, success: bool,
                        message_id: Optional[str] = None, error: Optional[str] = None,
                        sent_at: Optional[datetime] = None):
        # 1. Получаем из DB / создаём PP по post_id
        grouped = defaultdict(list)
        for result in send_results:
            key = (result.post_id, result.channel_id)
            grouped[key].append(result)
        
        # 2. Вычисляем статус для каждой группы
        aggregated_statuses = {}
        
        for (post_id, channel_id), results in grouped.items():
            if not results:
                aggregated_statuses[(post_id, channel_id)] = {
                    'status': ChannelResultStatus.PENDING,
                    'message_id': None,
                    'error': None,
                    'successful': 0,
                    'total': 0
                }
                continue
            
            # Подсчитываем успешные и неуспешные отправки
            total = len(results)
            successful = sum(1 for r in results if r.success)
            failed = total - successful

            # Ошибка (в случае FAILED)
            error = None
            if failed > 0:
                for r in results:
                    if r.error:
                        error = r.error
                        break
            # ID сообщения в Telegram (в случае OK)
            message_id = None
            for r in results:
                if r.success and r.message_id:
                    message_id = r.message_id
                    break

            # Логика определения общего статуса
            if failed == 0:
                status = ChannelResultStatus.OK
            elif successful == 0:
                status = ChannelResultStatus.FAILED
            elif successful > 0 and failed > 0:
                status = ChannelResultStatus.PARTIAL
            else:
                status = ChannelResultStatus.FAILED
            
            aggregated_statuses[(post_id, channel_id)] = {
                'status': status,
                'message_id': message_id,
                'error': error,
                'successful': successful,
                'total': total
            }
        
        return aggregated_statuses
    
    @staticmethod
    def create_detailed_report(send_results: List[SendResult]) -> Dict[str, Dict]:
        report = {}
        for result in send_results:
            if result.post_id not in report:
                report[result.post_id] = {
                    'total_payloads': 0,
                    'successful': 0,
                    'failed': 0,
                    'channels': {}
                }
            
            post_stats = report[result.post_id]
            post_stats['total_payloads'] += 1
            
            if result.channel_id not in post_stats['channels']:
                post_stats['channels'][result.channel_id] = {
                    'successful': 0,
                    'failed': 0
                }
            
            channel_stats = post_stats['channels'][result.channel_id]
            
            if result.success:
                post_stats['successful'] += 1
                channel_stats['successful'] += 1
            else:
                post_stats['failed'] += 1
                channel_stats['failed'] += 1
        
        return report"""