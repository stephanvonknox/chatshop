const request = require('supertest');
const app = require('../app');
const db = require('../config/database');

describe('Data Persistence Tests', () => {
    beforeAll(async () => {
        await db.query('INSERT INTO clients (name, email, phone) VALUES ("Test User", "test@example.com", "1234567890")');
    });

    it('should retrieve the inserted client', async () => {
        const res = await request(app).get('/clients');
        expect(res.body).toEqual(
            expect.arrayContaining([
                expect.objectContaining({ name: 'Test User', email: 'test@example.com' }),
            ])
        );
    });
});