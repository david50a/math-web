import sys
import os

# Add backend and backend/engine to path
backend_dir = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, backend_dir)
sys.path.insert(0, os.path.join(backend_dir, "engine"))

from word_problem.number_translator import (
    words_to_number,
    words_to_int,
    translate_words_to_numbers
)
from word_problem.pipeline import run_word_problem_pipeline_sync

def test_words_to_number():
    assert words_to_number("zero") == 0
    assert words_to_number("seven") == 7
    assert words_to_number("twelve") == 12
    assert words_to_number("twenty five") == 25
    assert words_to_number("forty two") == 42
    assert words_to_number("one hundred") == 100
    assert words_to_number("one hundred twenty five") == 125
    assert words_to_number("one hundred and twenty five") == 125
    assert words_to_number("three thousand five hundred") == 3500
    assert words_to_number("negative forty two") == -42
    assert words_to_number("minus eight") == -8
    assert words_to_number("three point five") == 3.5
    assert words_to_number("zero point seven five") == 0.75
    print("test_words_to_number: PASSED")

def test_translate_words_to_numbers_phrases():
    # 1. Sum and difference
    t1 = "The sum of two numbers is forty-two and their difference is eight."
    n1 = translate_words_to_numbers(t1)
    assert "42" in n1
    assert "8" in n1
    assert "2 numbers" in n1

    # 2. Motion with mixed fractions
    t2 = "A car travels at sixty miles per hour for two and a half hours."
    n2 = translate_words_to_numbers(t2)
    assert "60" in n2
    assert "2.5" in n2

    # 3. Multipliers and age
    t3 = "Alice is twice as old as Bob. In ten years she will be triple his age."
    n3 = translate_words_to_numbers(t3)
    assert "2 times" in n3
    assert "10 years" in n3
    assert "3 times" in n3

    # 4. Decimals and negatives
    t4 = "The temperature is zero point seven five degrees below zero."
    n4 = translate_words_to_numbers(t4)
    assert "0.75" in n4

    # 5. Percentages
    t5 = "A jacket has a twenty percent discount on its eighty dollar original price."
    n5 = translate_words_to_numbers(t5)
    assert "20 %" in n5
    assert "80" in n5

    # 6. Preserved idioms
    t6 = "They looked at one another and walked one by one."
    n6 = translate_words_to_numbers(t6)
    assert "one another" in n6
    assert "one by one" in n6

    # 7. Hebrew numbers
    t7 = "רכבת נוסעת במהירות של שישים קמש. סכום שני מספרים הוא עשרים וחמישה."
    n7 = translate_words_to_numbers(t7)
    assert "60" in n7
    assert "25" in n7

    print("test_translate_words_to_numbers_phrases: PASSED")

def test_pipeline_end_to_end_word_numbers():
    # 1. Sum and difference entirely in words
    res1 = run_word_problem_pipeline_sync("The sum of two numbers is forty-two and their difference is eight.")
    assert res1.success is True, f"Failed on sum/diff: {res1.final_answer}"
    assert res1.all_values.get("x") == 25.0
    assert res1.all_values.get("y") == 17.0

    # 2. Linear equation in words
    res2 = run_word_problem_pipeline_sync("Three times a number plus five is equal to twenty-six.")
    assert res2.success is True, f"Failed on linear verbal: {res2.final_answer}"
    assert res2.all_values.get("x") == 7.0

    # 3. Motion head-to-head in words
    res3 = run_word_problem_pipeline_sync("A cyclist rides at twenty-five km/h, while another rides at fifteen km/h. They start sixty kilometers apart and ride towards each other. When will they meet?")
    assert res3.success is True, f"Failed on motion: {res3.final_answer}"
    assert res3.all_values.get("t") == 1.5

    # 4. Ladder against wall (right triangle trigonometry with angle and distance)
    res4 = run_word_problem_pipeline_sync("ladder leans against a vertical wall, forming a 65 angle with the ground. If the base of the ladder is 2.5 meter away from the wall:How high up the wall does the ladder reach?")
    assert res4.success is True, f"Failed on ladder trig: {res4.final_answer}"
    assert abs(res4.all_values.get("h", 0) - 5.3613) < 0.01, f"Expected height ~5.3613m, got {res4.all_values.get('h')}"
    assert abs(res4.all_values.get("L", 0) - 5.9155) < 0.01, f"Expected ladder length ~5.9155m, got {res4.all_values.get('L')}"
    assert "5.3613" in res4.final_answer or "5.36" in res4.final_answer

    print("test_pipeline_end_to_end_word_numbers: PASSED")

if __name__ == "__main__":
    test_words_to_number()
    test_translate_words_to_numbers_phrases()
    test_pipeline_end_to_end_word_numbers()
    print("ALL NUMBER TRANSLATOR TESTS PASSED SUCCESSFULLY!")

