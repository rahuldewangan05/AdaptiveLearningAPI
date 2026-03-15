"""Seed script: populate the question_bank with sample aptitude questions.

Usage:
    python -m scripts.seed_question_bank

Requires a running PostgreSQL with the schema already applied (alembic upgrade head).
"""

import asyncio
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.config import settings
from app.models.question import QuestionBank, Topic

SAMPLE_TOPICS = [
    {"topic_name": "Speed & Distance", "category": "quantitative"},
    {"topic_name": "Percentages", "category": "quantitative"},
    {"topic_name": "Profit & Loss", "category": "quantitative"},
    {"topic_name": "Time & Work", "category": "quantitative"},
    {"topic_name": "Number Series", "category": "logical"},
    {"topic_name": "Coding-Decoding", "category": "logical"},
    {"topic_name": "Blood Relations", "category": "logical"},
    {"topic_name": "Syllogisms", "category": "logical"},
    {"topic_name": "Synonyms & Antonyms", "category": "verbal"},
    {"topic_name": "Reading Comprehension", "category": "verbal"},
]

SAMPLE_QUESTIONS = [
    # Speed & Distance
    {
        "topic": "Speed & Distance",
        "questions": [
            {
                "question": "A train travels 120 km in 2 hours. What is its speed?",
                "option_a": "40 km/h", "option_b": "50 km/h", "option_c": "60 km/h", "option_d": "70 km/h",
                "correct_option": "C", "level": "easy",
            },
            {
                "question": "Two trains are moving in opposite directions at 60 km/h and 90 km/h. They cross each other in 12 seconds. What is the sum of their lengths?",
                "option_a": "400 m", "option_b": "500 m", "option_c": "600 m", "option_d": "300 m",
                "correct_option": "B", "level": "medium",
            },
            {
                "question": "A boat goes 30 km upstream and 44 km downstream in 10 hours. In 13 hours it goes 40 km upstream and 55 km downstream. Find the speed of the stream.",
                "option_a": "3 km/h", "option_b": "4 km/h", "option_c": "5 km/h", "option_d": "2 km/h",
                "correct_option": "A", "level": "hard",
            },
        ],
    },
    # Percentages
    {
        "topic": "Percentages",
        "questions": [
            {
                "question": "What is 25% of 200?",
                "option_a": "40", "option_b": "50", "option_c": "60", "option_d": "45",
                "correct_option": "B", "level": "easy",
            },
            {
                "question": "If the price of a commodity increases by 20% and then decreases by 20%, what is the net change?",
                "option_a": "No change", "option_b": "4% decrease", "option_c": "4% increase", "option_d": "2% decrease",
                "correct_option": "B", "level": "medium",
            },
            {
                "question": "In an election between two candidates, the winning candidate got 56% of the total valid votes. 20% of the votes were invalid. If the total number of votes was 7500, how many valid votes did the losing candidate get?",
                "option_a": "2640", "option_b": "2560", "option_c": "2400", "option_d": "2700",
                "correct_option": "A", "level": "hard",
            },
        ],
    },
    # Profit & Loss
    {
        "topic": "Profit & Loss",
        "questions": [
            {
                "question": "An article was bought for $100 and sold for $120. What is the profit percentage?",
                "option_a": "15%", "option_b": "20%", "option_c": "25%", "option_d": "10%",
                "correct_option": "B", "level": "easy",
            },
            {
                "question": "A shopkeeper marks his goods 30% above cost price but allows a discount of 10%. His profit percentage is?",
                "option_a": "15%", "option_b": "17%", "option_c": "20%", "option_d": "12%",
                "correct_option": "B", "level": "medium",
            },
            {
                "question": "A man sells two articles at $99 each. On one he gains 10% and on the other he loses 10%. What is his overall gain or loss?",
                "option_a": "1% loss", "option_b": "No gain no loss", "option_c": "1% gain", "option_d": "2% loss",
                "correct_option": "A", "level": "hard",
            },
        ],
    },
    # Time & Work
    {
        "topic": "Time & Work",
        "questions": [
            {
                "question": "A can do a work in 10 days and B in 15 days. In how many days will they finish it together?",
                "option_a": "5 days", "option_b": "6 days", "option_c": "7 days", "option_d": "8 days",
                "correct_option": "B", "level": "easy",
            },
            {
                "question": "A and B can do a piece of work in 12 days, B and C in 15 days, C and A in 20 days. In how many days can all three together finish the work?",
                "option_a": "8 days", "option_b": "10 days", "option_c": "12 days", "option_d": "9 days",
                "correct_option": "B", "level": "medium",
            },
            {
                "question": "A can do a work in 6 days and B in 8 days. They work together for 2 days and then A leaves. How many more days will B take to finish the remaining work?",
                "option_a": "3.5 days", "option_b": "2.67 days", "option_c": "3.33 days", "option_d": "4 days",
                "correct_option": "C", "level": "hard",
            },
        ],
    },
    # Number Series
    {
        "topic": "Number Series",
        "questions": [
            {
                "question": "What comes next: 2, 4, 6, 8, ?",
                "option_a": "9", "option_b": "10", "option_c": "11", "option_d": "12",
                "correct_option": "B", "level": "easy",
            },
            {
                "question": "Find the next number: 1, 1, 2, 3, 5, 8, ?",
                "option_a": "11", "option_b": "12", "option_c": "13", "option_d": "14",
                "correct_option": "C", "level": "medium",
            },
            {
                "question": "Find the missing number: 2, 6, 12, 20, 30, ?",
                "option_a": "40", "option_b": "42", "option_c": "36", "option_d": "38",
                "correct_option": "B", "level": "hard",
            },
        ],
    },
    # Coding-Decoding
    {
        "topic": "Coding-Decoding",
        "questions": [
            {
                "question": "If CAT is coded as 3120, how is DOG coded?",
                "option_a": "4157", "option_b": "4157", "option_c": "41507", "option_d": "4157",
                "correct_option": "A", "level": "easy",
            },
            {
                "question": "In a certain code, APPLE is written as ELPPA. How is MANGO written?",
                "option_a": "OGNAM", "option_b": "OGANM", "option_c": "MGANO", "option_d": "GNAMO",
                "correct_option": "A", "level": "medium",
            },
            {
                "question": "If ROAD is coded as URDG in a certain code, what is coded as VTGC?",
                "option_a": "SQAD", "option_b": "STAR", "option_c": "STAY", "option_d": "STAB",
                "correct_option": "A", "level": "hard",
            },
        ],
    },
    # Blood Relations
    {
        "topic": "Blood Relations",
        "questions": [
            {
                "question": "Pointing to a man, a woman said 'He is the son of my father's only daughter.' How is the man related to the woman?",
                "option_a": "Brother", "option_b": "Nephew", "option_c": "Son", "option_d": "Cousin",
                "correct_option": "C", "level": "easy",
            },
            {
                "question": "A is the father of B. C is the brother of A. D is the son of C. What is D to B?",
                "option_a": "Uncle", "option_b": "Cousin", "option_c": "Nephew", "option_d": "Brother",
                "correct_option": "B", "level": "medium",
            },
            {
                "question": "P is the mother of Q and R. If S is the husband of R, how is Q related to S?",
                "option_a": "Brother-in-law", "option_b": "Sister-in-law", "option_c": "Cannot be determined", "option_d": "Cousin",
                "correct_option": "C", "level": "hard",
            },
        ],
    },
    # Syllogisms
    {
        "topic": "Syllogisms",
        "questions": [
            {
                "question": "All dogs are animals. All animals are living beings. Conclusion: All dogs are living beings. Is this valid?",
                "option_a": "Yes", "option_b": "No", "option_c": "Cannot be determined", "option_d": "Partially valid",
                "correct_option": "A", "level": "easy",
            },
            {
                "question": "Some cats are dogs. All dogs are animals. Conclusion I: Some cats are animals. Conclusion II: All animals are cats.",
                "option_a": "Only I follows", "option_b": "Only II follows", "option_c": "Both follow", "option_d": "Neither follows",
                "correct_option": "A", "level": "medium",
            },
            {
                "question": "No fish is a bird. Some birds are horses. Conclusion I: No fish is a horse. Conclusion II: Some horses are not fish.",
                "option_a": "Only I follows", "option_b": "Only II follows", "option_c": "Both follow", "option_d": "Neither follows",
                "correct_option": "B", "level": "hard",
            },
        ],
    },
    # Synonyms & Antonyms
    {
        "topic": "Synonyms & Antonyms",
        "questions": [
            {
                "question": "What is the synonym of 'Happy'?",
                "option_a": "Sad", "option_b": "Joyful", "option_c": "Angry", "option_d": "Tired",
                "correct_option": "B", "level": "easy",
            },
            {
                "question": "What is the antonym of 'Benevolent'?",
                "option_a": "Kind", "option_b": "Generous", "option_c": "Malevolent", "option_d": "Charitable",
                "correct_option": "C", "level": "medium",
            },
            {
                "question": "Choose the word most nearly opposite to 'Ephemeral':",
                "option_a": "Transient", "option_b": "Permanent", "option_c": "Brief", "option_d": "Fleeting",
                "correct_option": "B", "level": "hard",
            },
        ],
    },
    # Reading Comprehension
    {
        "topic": "Reading Comprehension",
        "questions": [
            {
                "question": "The passage states that water boils at 100°C at sea level. At what temperature does water boil at sea level?",
                "option_a": "90°C", "option_b": "100°C", "option_c": "110°C", "option_d": "120°C",
                "correct_option": "B", "level": "easy",
            },
            {
                "question": "Based on the passage about climate change, what is the primary driver of rising sea levels?",
                "option_a": "Volcanic activity", "option_b": "Thermal expansion and ice melt", "option_c": "Increased rainfall", "option_d": "Tectonic shifts",
                "correct_option": "B", "level": "medium",
            },
            {
                "question": "The author's tone in the passage about AI ethics can best be described as:",
                "option_a": "Optimistic", "option_b": "Indifferent", "option_c": "Cautiously concerned", "option_d": "Hostile",
                "correct_option": "C", "level": "hard",
            },
        ],
    },
]


async def seed():
    engine = create_async_engine(settings.database_url, pool_size=5)
    factory = async_sessionmaker(engine, expire_on_commit=False)

    async with factory() as session:
        # Seed topics
        topic_map: dict[str, uuid.UUID] = {}
        for t in SAMPLE_TOPICS:
            result = await session.execute(
                select(Topic).where(Topic.topic_name == t["topic_name"])
            )
            existing = result.scalar_one_or_none()
            if existing:
                topic_map[t["topic_name"]] = existing.topic_id
                print(f"  Topic already exists: {t['topic_name']}")
            else:
                topic = Topic(topic_name=t["topic_name"], category=t["category"])
                session.add(topic)
                await session.flush()
                topic_map[t["topic_name"]] = topic.topic_id
                print(f"  Created topic: {t['topic_name']}")

        # Seed questions
        total_created = 0
        for group in SAMPLE_QUESTIONS:
            topic_name = group["topic"]
            topic_id = topic_map[topic_name]
            for q in group["questions"]:
                question = QuestionBank(
                    topic_id=topic_id,
                    question=q["question"],
                    option_a=q["option_a"],
                    option_b=q["option_b"],
                    option_c=q["option_c"],
                    option_d=q["option_d"],
                    correct_option=q["correct_option"],
                    level=q["level"],
                )
                session.add(question)
                total_created += 1

        await session.commit()
        print(f"\nSeeded {len(topic_map)} topics and {total_created} questions.")

    await engine.dispose()


if __name__ == "__main__":
    print("Seeding question bank...")
    asyncio.run(seed())
    print("Done!")
