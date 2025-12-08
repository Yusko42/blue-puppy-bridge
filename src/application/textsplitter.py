from typing import List, Tuple, Optional
from dataclasses import dataclass
import re

@dataclass
class TextEntity:
    type: str
    offset: int
    length: int
    url: Optional[str] = None  # Только для text_link

@dataclass
class TextChunk:
    text: str
    entities: List[TextEntity]
    is_last_chunk: bool = False

class VkTextParser:
    """Парсит текст VK, извлекает ссылки и преобразует их в Telegram-сущности"""
    
    VK_INTERNAL_LINK = re.compile(r'\[(id\d+|vk\.com/[^\|\]]+)\|([^\]]+)\]')
    VK_EXTERNAL_LINK = re.compile(r'\[#alias\|([^\|]+)\|([^\]]+)\]')
    URL_PATTERN = re.compile(r'https?://\S+')
    
    @staticmethod
    def parse_vk_text(text: str) -> Tuple[str, List[TextEntity]]:
        entities = []
        clean_text = ""
        offset = 0
        
        i = 0
        while i < len(text):
            # Внутренняя ссылка VK
            internal_match = VkTextParser.VK_INTERNAL_LINK.match(text[i:])
            if internal_match:
                vk_ref, link_text = internal_match.groups()
                
                # Формируем URL для VK
                if vk_ref.startswith('id'):
                    url = f"https://vk.com/{vk_ref}"
                else:
                    url = f"https://{vk_ref}"
                
                # Добавляем сущность
                entities.append(TextEntity(
                    type='text_link',
                    offset=offset,
                    length=len(link_text),
                    url=url
                ))
                
                clean_text += link_text
                offset += len(link_text)
                i += len(internal_match.group(0))
                continue
            
            # Внешняя ссылка VK
            external_match = VkTextParser.VK_EXTERNAL_LINK.match(text[i:])
            if external_match:
                short_url, full_url = external_match.groups()
                
                # Для Telegram используем короткий текст с полной ссылкой
                entities.append(TextEntity(
                    type='text_link',
                    offset=offset,
                    length=len(short_url),
                    url=full_url
                ))
                
                clean_text += short_url
                offset += len(short_url)
                i += len(external_match.group(0))
                continue
            
            # Обычный текст
            clean_text += text[i]
            offset += 1
            i += 1
        
        return clean_text, entities

class TextSplitter:
    """Разбиение текста с учётом сущностей и ограничений"""
    def __init__(self, max_length_no_media: int = 4096, max_length_with_media: int = 1024):
        self.max_length_no_media = max_length_no_media
        self.max_length_with_media = max_length_with_media
    
    def split_text(self, text: str, entities: List[TextEntity], has_media: bool = False) -> List[TextChunk]:
        max_len = self.max_length_with_media if has_media else self.max_length_no_media
        
        # Если текст уже помещается - возвращаем как есть
        if len(text) <= max_len:
            return [TextChunk(text=text, entities=entities, is_last_chunk=True)]
        
        chunks = []
        current_pos = 0
        
        while current_pos < len(text):
            chunk_end = min(current_pos + max_len, len(text))
            
            # Если не конец текста, ищем место для разбиения
            if chunk_end < len(text):
                # Ищем последний пробел, точку, запятую и т.д.
                split_pos = self._find_split_position(text, current_pos, chunk_end)
                
                # Если не нашли хорошую позицию - разбиваем по границе слова
                if split_pos <= current_pos:
                    split_pos = self._find_word_boundary(text, current_pos, chunk_end)
            else:
                split_pos = chunk_end
            
            chunk_text = text[current_pos:split_pos].rstrip()
            
            # Фильтруем сущности, которые попадают в этот чанк
            chunk_entities = self._filter_entities_for_chunk(entities, current_pos, split_pos)
            
            # Смещаем offset сущностей относительно начала чанка
            adjusted_entities = self._adjust_entities_offset(chunk_entities, current_pos)
            
            chunks.append(TextChunk(
                text=chunk_text,
                entities=adjusted_entities,
                is_last_chunk=(split_pos == len(text))
            ))
            
            current_pos = split_pos
        
        if chunks:
            chunks[-1].is_last_chunk = True
        
        return chunks
    
    def _find_split_position(self, text: str, start: int, max_end: int) -> int:
        """Находит позицию для разбиения"""
        delimiters = ['. ', '! ', '? ', '; ', ', ', ' ', '']
        
        for delimiter in delimiters:
            if delimiter:
                pos = text.rfind(delimiter, start, max_end)
                if pos != -1:
                    return pos + len(delimiter)
            else:
                return max_end
        
        return max_end
    
    def _find_word_boundary(self, text: str, start: int, max_end: int) -> int:
        """Находит границу слова для разбиения"""
        pos = max_end
        while pos > start and text[pos-1].isalnum():
            pos -= 1
        
        # Если слово слишком длинное (не помещается целиком), вынужденно разбиваем
        if pos == start:
            return max_end
        
        return pos
    
    def _filter_entities_for_chunk(self, entities: List[TextEntity], chunk_start: int, chunk_end: int) -> List[TextEntity]:
        """Оставляет только сущности, полностью попадающие в чанк"""
        filtered = []
        
        for entity in entities:
            entity_end = entity.offset + entity.length
            
            if entity.offset >= chunk_start and entity_end <= chunk_end:
                filtered.append(entity)
            # Сущность пересекает границу чанка - разбивать нельзя
            elif (entity.offset < chunk_end and entity_end > chunk_start):
                # Для упрощения - не включаем частично пересекающиеся сущности
                pass
        
        return filtered
    
    def _adjust_entities_offset(self, entities: List[TextEntity], chunk_start: int) -> List[TextEntity]:
        """Смещает offset сущностей относительно начала чанка"""
        adjusted = []
        
        for entity in entities:
            adjusted_entity = TextEntity(
                type=entity.type,
                offset=entity.offset - chunk_start,
                length=entity.length,
                url=entity.url
            )
            adjusted.append(adjusted_entity)
        
        return adjusted

# Итератор нужен для раздачи уникальных чанков различным Payload, вне зависимости от их количества
class TextIterator:
    """Итератор по частям текста для последовательного использования"""
    def __init__(self, text: str, entities: List[TextEntity], has_media: bool):
        self.text = text
        self.entities = entities
        self.has_media = has_media
        self.splitter = TextSplitter()
        self.chunks = self.splitter.split_text(text, entities, has_media)
        self.current_index = 0
    
    def has_next(self) -> bool:
        return self.current_index < len(self.chunks)
    
    def get_next(self) -> Optional[TextChunk]:
        if not self.has_next():
            return None
        chunk = self.chunks[self.current_index]
        self.current_index += 1
        return chunk
    
    def peek_next(self) -> Optional[TextChunk]:
        if self.has_next():
            return self.chunks[self.current_index]
        return None
    
    def reset(self):
        self.current_index = 0
    
    def get_all(self) -> List[TextChunk]:
        return self.chunks.copy()