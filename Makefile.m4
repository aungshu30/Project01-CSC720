CC = gcc
LIBURING ?= $(HOME)/local
CFLAGS = -O2 -Wall -Wextra -Iinclude -I$(LIBURING)/include
LDFLAGS = -L$(LIBURING)/lib -Wl,-rpath,$(LIBURING)/lib -luring -lpthread -lm

all: analyze_study_c

unit_test_controller: src/adaptive_controller.c src/unit_test_controller.c
	$(CC) $(CFLAGS) src/adaptive_controller.c src/unit_test_controller.c -o unit_test_controller $(LDFLAGS)

study_c_task: src/study_c_competing_task.c
	$(CC) -O2 -Wall src/study_c_competing_task.c -o study_c_task -lm

analyze_study_c: src/analyze_study_c.c
	$(CC) -O2 -Wall src/analyze_study_c.c -o analyze_study_c -lm

test: all
	./analyze_study_c

clean:
	rm -f unit_test_controller study_c_task analyze_study_c *.o