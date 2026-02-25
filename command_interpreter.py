import os
import struct
from constants import SIGNATURE
from virtual_memory_array import VirtualMemoryArray

class CommandInterpreter:
    def __init__(self):
        self.vm_array = None
        self.current_file = None
    
    def run(self):
        while True:
            try:
                command = input("VM> ").strip()
                if not command:
                    continue
                
                parts = command.split()
                cmd = parts[0].lower()
                
                if cmd == "exit":
                    if self.vm_array:
                        self.vm_array.close()
                    print("Программа завершена")
                    break
                
                elif cmd == "help":
                    self._help(parts[1:] if len(parts) > 1 else [])
                
                elif cmd == "create":
                    self._create(parts[1:])
                
                elif cmd == "open":
                    self._open(parts[1:])
                
                elif cmd == "input":
                    self._input(parts[1:])
                
                elif cmd == "print":
                    self._print(parts[1:])
                
                else:
                    print(f"Неизвестная команда: {cmd}")
            
            except Exception as e:
                print(f"Ошибка: {e}")
    
    def _help(self, args):
        help_text = """
Доступные команды:
  create имя_файла int - создать массив целых чисел
  create имя_файла char(длина) - создать массив строк фиксированной длины
  create имя_файла varchar(макс_длина) - создать массив строк переменной длины
  open имя_файла - открыть существующий массив
  input индекс значение - записать значение в элемент
  print индекс - вывести значение элемента
  help [имя_файла] - показать справку
  exit - завершить программу
        """
        
        if args:
            filename = args[0]
            try:
                with open(filename, 'w', encoding='utf-8') as f:
                    f.write(help_text)
                print(f"Справка сохранена в файл {filename}")
            except:
                print(help_text)
        else:
            print(help_text)
    
    def _create(self, args):
        if len(args) < 2:
            print("Использование: create имя_файла int|char(длина)|varchar(макс_длина)")
            return
        
        filename = args[0]
        type_spec = args[1]
        
        if type_spec == "int":
            array_type = "int"
            string_length = 0
        elif type_spec.startswith("char(") and type_spec.endswith(")"):
            array_type = "char"
            string_length = int(type_spec[5:-1])
        elif type_spec.startswith("varchar(") and type_spec.endswith(")"):
            array_type = "varchar"
            string_length = int(type_spec[8:-1])
        else:
            print("Неверный формат типа")
            return
        
        try:
            size = int(input("Введите размер массива: "))
            if size <= 0:
                print("Размер должен быть положительным")
                return
            
            if self.vm_array:
                self.vm_array.close()
            
            self.vm_array = VirtualMemoryArray(filename, size, array_type, string_length)
            self.current_file = filename
            print(f"Массив {filename} создан успешно")
        
        except Exception as e:
            print(f"Ошибка при создании: {e}")
    
    def _open(self, args):
        if len(args) < 1:
            print("Использование: open имя_файла")
            return
        
        filename = args[0]
        
        if not os.path.exists(filename):
            print(f"Файл {filename} не существует")
            return
        
        try:
            with open(filename, 'rb') as f:
                signature = f.read(2)
                if signature != SIGNATURE:
                    print("Неверный формат файла")
                    return
                
                size_data = f.read(8)
                array_size = struct.unpack('L', size_data)[0]
                
                type_byte = f.read(1)
                
                if type_byte == b'I':
                    array_type = "int"
                    string_length = 0
                elif type_byte == b'C':
                    string_length = struct.unpack('H', f.read(2))[0]
                    array_type = "char"
                elif type_byte == b'V':
                    string_length = struct.unpack('H', f.read(2))[0]
                    array_type = "varchar"
                else:
                    print("Неизвестный тип массива")
                    return
            
            if self.vm_array:
                self.vm_array.close()
            
            self.vm_array = VirtualMemoryArray(filename, array_size, array_type, string_length)
            self.current_file = filename
            print(f"Массив {filename} открыт успешно")
        
        except Exception as e:
            print(f"Ошибка при открытии: {e}")
    
    def _input(self, args):
        if not self.vm_array:
            print("Сначала откройте или создайте массив")
            return
        
        if len(args) < 2:
            print("Использование: input индекс значение")
            return
        
        try:
            index = int(args[0])
            value = args[1]
            
            if value.startswith('"') and value.endswith('"'):
                value = value[1:-1]
            
            self.vm_array.write(index, value)
            print(f"Значение записано в элемент {index}")
        
        except IndexError:
            print("Индекс выходит за границы массива")
        except Exception as e:
            print(f"Ошибка при записи: {e}")
    
    def _print(self, args):
        if not self.vm_array:
            print("Сначала откройте или создайте массив")
            return
        
        if len(args) < 1:
            print("Использование: print индекс")
            return
        
        try:
            index = int(args[0])
            value = self.vm_array.read(index)
            
            if value is None:
                print(f"Элемент {index} не инициализирован")
            else:
                if isinstance(value, str):
                    print(f"[{index}] = \"{value}\"")
                else:
                    print(f"[{index}] = {value}")
        
        except IndexError:
            print("Индекс выходит за границы массива")
        except Exception as e:
            print(f"Ошибка при чтении: {e}")