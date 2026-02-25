import os
import struct
import time
from constants import PAGE_SIZE, SIGNATURE, BUFFER_SIZE
from page import Page

class VirtualMemoryArray:
    def __init__(self, filename: str, array_size: int, array_type: str, string_length: int = 0):
        self.filename = filename
        self.array_size = array_size
        self.array_type = array_type
        self.string_length = string_length
        self.data_file = None
        self.strings_file = None
        self.pages_count = 0
        self.elements_per_page = 0
        self.page_buffer = [None] * BUFFER_SIZE
        
        file_exists = os.path.exists(filename)
        
        if array_type == 'int':
            self.elements_per_page = PAGE_SIZE // 4
            self.pages_count = (array_size + self.elements_per_page - 1) // self.elements_per_page
        elif array_type == 'char':
            self.elements_per_page = 128
            self.pages_count = (array_size + self.elements_per_page - 1) // self.elements_per_page
        elif array_type == 'varchar':
            self.elements_per_page = 128
            self.pages_count = (array_size + self.elements_per_page - 1) // self.elements_per_page
        
        if not file_exists:
            self._create_files()
        
        self.data_file = open(filename, 'r+b')
        
        if array_type == 'varchar':
            strings_filename = filename + '.str'
            if not os.path.exists(strings_filename):
                self.strings_file = open(strings_filename, 'w+b')
            else:
                self.strings_file = open(strings_filename, 'r+b')
        
        self._load_initial_pages()
    
    def _create_files(self):
        with open(self.filename, 'wb') as f:
            f.write(SIGNATURE)
            
            if self.array_type == 'int':
                f.write(struct.pack('Lc', self.array_size, b'I'))
                header_size = f.tell()
                f.write(b'\x00' * (PAGE_SIZE - header_size))
                
                for page_num in range(self.pages_count):
                    bitmap_size = (self.elements_per_page + 7) // 8
                    f.write(b'\x00' * bitmap_size)
                    f.write(b'\x00' * PAGE_SIZE)
            
            elif self.array_type == 'char':
                f.write(struct.pack('LcH', self.array_size, b'C', self.string_length))
                header_size = f.tell()
                f.write(b'\x00' * (PAGE_SIZE - header_size))
                
                for page_num in range(self.pages_count):
                    bitmap_size = (self.elements_per_page + 7) // 8
                    f.write(b'\x00' * bitmap_size)
                    page_data_size = self.elements_per_page * self.string_length
                    f.write(b'\x00' * page_data_size)
                    f.write(b'\x00' * (PAGE_SIZE - page_data_size))
            
            elif self.array_type == 'varchar':
                f.write(struct.pack('LcH', self.array_size, b'V', self.string_length))
                header_size = f.tell()
                f.write(b'\x00' * (PAGE_SIZE - header_size))
                
                for page_num in range(self.pages_count):
                    bitmap_size = (self.elements_per_page + 7) // 8
                    f.write(b'\x00' * bitmap_size)
                    page_data_size = self.elements_per_page * 4
                    f.write(b'\x00' * page_data_size)
                    f.write(b'\x00' * (PAGE_SIZE - page_data_size))
    
    def _load_initial_pages(self):
        pages_to_load = min(BUFFER_SIZE, self.pages_count)
        for i in range(pages_to_load):
            self._load_page(i, i)
    
    def _load_page(self, buffer_index: int, page_number: int):
        if self.page_buffer[buffer_index] is not None and self.page_buffer[buffer_index].modified:
            self._save_page(buffer_index)
        
        page = Page(page_number)
        
        self.data_file.seek(PAGE_SIZE + page_number * (PAGE_SIZE + (self.elements_per_page + 7) // 8))
        
        bitmap_size = (self.elements_per_page + 7) // 8
        page.bitmap = bytearray(self.data_file.read(bitmap_size))
        
        page.data = bytearray(self.data_file.read(PAGE_SIZE))
        
        self.page_buffer[buffer_index] = page
    
    def _save_page(self, buffer_index: int):
        page = self.page_buffer[buffer_index]
        if not page or not page.modified:
            return
        
        self.data_file.seek(PAGE_SIZE + page.page_number * (PAGE_SIZE + (self.elements_per_page + 7) // 8))
        
        self.data_file.write(page.bitmap)
        self.data_file.write(page.data)
        
        page.modified = False
    
    def _find_page_in_buffer(self, page_number: int) -> int:
        for i, page in enumerate(self.page_buffer):
            if page and page.page_number == page_number:
                return i
        return -1
    
    def _find_victim_page(self) -> int:
        oldest_time = time.time()
        victim_index = 0
        
        for i, page in enumerate(self.page_buffer):
            if page is None:
                return i
            if page.access_time < oldest_time:
                oldest_time = page.access_time
                victim_index = i
        
        return victim_index
    
    def _get_page_for_element(self, index: int) -> int:
        if index < 0 or index >= self.array_size:
            raise IndexError("Индекс выходит за границы массива")
        
        page_number = index // self.elements_per_page
        
        buffer_index = self._find_page_in_buffer(page_number)
        
        if buffer_index == -1:
            buffer_index = self._find_victim_page()
            
            if self.page_buffer[buffer_index] is not None:
                self._save_page(buffer_index)
            
            self._load_page(buffer_index, page_number)
        
        self.page_buffer[buffer_index].access_time = time.time()
        
        return buffer_index
    
    def _get_element_offset(self, index: int):
        page_number = index // self.elements_per_page
        element_in_page = index % self.elements_per_page
        
        if self.array_type == 'int':
            offset = element_in_page * 4
        elif self.array_type == 'char':
            offset = element_in_page * self.string_length
        elif self.array_type == 'varchar':
            offset = element_in_page * 4
        
        return page_number, offset
    
    def _check_bit(self, bitmap: bytearray, bit_index: int) -> bool:
        byte_index = bit_index // 8
        bit_offset = bit_index % 8
        return bool(bitmap[byte_index] & (1 << bit_offset))
    
    def _set_bit(self, bitmap: bytearray, bit_index: int):
        byte_index = bit_index // 8
        bit_offset = bit_index % 8
        bitmap[byte_index] |= (1 << bit_offset)
    
    def read(self, index: int):
        buffer_index = self._get_page_for_element(index)
        page = self.page_buffer[buffer_index]
        
        element_in_page = index % self.elements_per_page
        
        if not self._check_bit(page.bitmap, element_in_page):
            return None
        
        if self.array_type == 'int':
            offset = element_in_page * 4
            value = struct.unpack('i', page.data[offset:offset+4])[0]
            return value
        
        elif self.array_type == 'char':
            offset = element_in_page * self.string_length
            value = page.data[offset:offset+self.string_length].decode('utf-8').rstrip('\x00')
            return value
        
        elif self.array_type == 'varchar':
            offset = element_in_page * 4
            string_offset = struct.unpack('i', page.data[offset:offset+4])[0]
            
            if string_offset == 0:
                return None
            
            self.strings_file.seek(string_offset)
            length = struct.unpack('i', self.strings_file.read(4))[0]
            value = self.strings_file.read(length).decode('utf-8')
            return value
    
    def write(self, index: int, value):
        buffer_index = self._get_page_for_element(index)
        page = self.page_buffer[buffer_index]
        
        element_in_page = index % self.elements_per_page
        
        if self.array_type == 'int':
            offset = element_in_page * 4
            struct.pack_into('i', page.data, offset, int(value))
        
        elif self.array_type == 'char':
            offset = element_in_page * self.string_length
            str_value = str(value)[:self.string_length].ljust(self.string_length, '\x00')
            page.data[offset:offset+self.string_length] = str_value.encode('utf-8')
        
        elif self.array_type == 'varchar':
            offset = element_in_page * 4
            
            self.strings_file.seek(0, 2)
            string_offset = self.strings_file.tell()
            
            str_value = str(value)
            self.strings_file.write(struct.pack('i', len(str_value)))
            self.strings_file.write(str_value.encode('utf-8'))
            
            struct.pack_into('i', page.data, offset, string_offset)
        
        self._set_bit(page.bitmap, element_in_page)
        page.modified = True
    
    def close(self):
        for i in range(len(self.page_buffer)):
            self._save_page(i)
        
        if self.data_file:
            self.data_file.close()
        
        if self.strings_file:
            self.strings_file.close()